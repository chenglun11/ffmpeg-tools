import hashlib
import io
import zipfile

import httpx
import pytest

from ffmpeg_tui import ffmpeg_sources as sources


def package(name, content=b"binary"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(name, content)
    return data.getvalue()


@pytest.fixture
def network(monkeypatch):
    wheel = package("imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v9.0")
    key = "darwin-arm64"
    monkeypatch.setitem(
        sources._WHEELS, key, (sources.download_urls(key)[1], hashlib.sha256(wheel).hexdigest())
    )
    requests = []
    responses = []

    def handler(request):
        requests.append(request.url.host)
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client)
    return requests, responses, wheel


@pytest.mark.asyncio
async def test_primary_only(tmp_path, network):
    requests, responses, wheel = network
    responses.append(httpx.Response(200, content=wheel))
    result = await sources.install_ffmpeg("darwin-arm64", tmp_path / "bin")
    assert result.read_bytes() == b"binary"
    assert requests == ["github.com"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError("DNS"),
        httpx.ReadTimeout("timeout"),
        httpx.Response(503),
        httpx.Response(200, content=b"corrupt"),
    ],
)
async def test_fallback(tmp_path, network, failure):
    requests, responses, wheel = network
    responses.extend([failure, httpx.Response(200, content=wheel)])
    messages = []
    result = await sources.install_ffmpeg("darwin-arm64", tmp_path / "bin", status=messages.append)
    assert requests == ["github.com", "files.pythonhosted.org"]
    assert "PyPI" in messages[-1]
    assert result.read_bytes() == b"binary"
    assert list(tmp_path.iterdir()) == [result.parent]


@pytest.mark.asyncio
async def test_failure_preserves_installation(tmp_path, network):
    _, responses, wheel = network
    responses.extend([httpx.Response(404), httpx.Response(200, content=wheel)])
    dest = tmp_path / "bin"
    dest.mkdir()
    original = dest / "ffmpeg"
    original.write_bytes(b"original")
    with pytest.raises(RuntimeError) as error:
        await sources.install_ffmpeg("darwin-arm64", dest, verify=lambda path: False)
    assert "GitHub：HTTP 404" in str(error.value)
    assert "PyPI：FFmpeg 无法运行" in str(error.value)
    assert original.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.asyncio
async def test_windows_bundle(tmp_path, network):
    requests, responses, _ = network
    responses.append(httpx.Response(200, content=package("build/bin/ffmpeg.exe")))
    result = await sources.install_ffmpeg("win64", tmp_path / "bin")
    assert result.name == "ffmpeg.exe"
    assert requests == ["github.com"]


@pytest.mark.parametrize("key", sources.PLATFORMS)
def test_independent_hosts(key):
    primary, backup = sources.download_urls(key)
    assert primary.startswith("https://github.com/")
    assert backup.startswith("https://files.pythonhosted.org/")


@pytest.mark.asyncio
async def test_linux_bundle_includes_probe(tmp_path, network):
    import tarfile

    _, responses, _ = network
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:xz") as tar:
        for name in ("ffmpeg", "ffprobe"):
            member = tarfile.TarInfo(f"release/bin/{name}")
            member.size = len(name)
            tar.addfile(member, io.BytesIO(name.encode()))
    responses.append(httpx.Response(200, content=data.getvalue()))
    result = await sources.install_ffmpeg("linux-arm64", tmp_path / "bin")
    assert result.read_bytes() == b"ffmpeg"
    assert result.with_name("ffprobe").read_bytes() == b"ffprobe"


@pytest.mark.asyncio
async def test_rejects_missing_binary_and_bad_checksum(tmp_path, network):
    _, responses, _ = network
    responses.extend(
        [
            httpx.Response(200, content=package("readme.txt")),
            httpx.Response(200, content=package("imageio_ffmpeg/binaries/ffmpeg-win64.exe")),
        ]
    )
    with pytest.raises(RuntimeError) as error:
        await sources.install_ffmpeg("win64", tmp_path / "bin")
    assert "缺少 FFmpeg" in str(error.value)
    assert "SHA-256" in str(error.value)
    assert not (tmp_path / "bin" / "ffmpeg.exe").exists()
