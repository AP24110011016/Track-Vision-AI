"""
Contract test: the Colab service (ml_engine/diffusion/inference.py) and the
backend client (generation_client.RemoteDiffusionClient) speak the same API.

torch and the diffusion pipeline are replaced by tiny fakes, so this runs on
any laptop. It checks the HTTP contract, not image quality.
"""
import sys
import threading
import types

from PIL import Image
from werkzeug.serving import make_server

from ml_engine.diffusion.generation_client import GenerationError, GenerationRequest, RemoteDiffusionClient


class _FakeGenerator:
    def __init__(self, device=None):
        self.seed = None

    def manual_seed(self, seed):
        self.seed = seed
        return self


class _FakePipeline:
    device = "cuda:0"

    def __call__(self, prompt, negative_prompt, guidance_scale, num_inference_steps, width, height, generator):
        shade = generator.seed % 255
        return types.SimpleNamespace(images=[Image.new("RGB", (width, height), (shade, 100, 120))])


def _start_service(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(Generator=_FakeGenerator))
    from ml_engine.diffusion import inference
    app = inference.create_service_app(_FakePipeline(), "fake/model", "rev123", "secret-token")
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


def test_client_and_service_contract(monkeypatch):
    server, url = _start_service(monkeypatch)
    try:
        client = RemoteDiffusionClient(url, "secret-token", timeout_seconds=10)
        assert client.health()["model_id"] == "fake/model"
        result = client.generate(GenerationRequest("a parcel", "text", 7, 7.5, 20, 256, 256, 2))
        assert result.model_id == "fake/model" and result.model_version == "rev123"
        assert [seed for seed, _ in result.images] == [7, 8]
        assert result.images[0][1].startswith(b"\x89PNG")
    finally:
        server.shutdown()


def test_service_rejects_wrong_token(monkeypatch):
    server, url = _start_service(monkeypatch)
    try:
        client = RemoteDiffusionClient(url, "wrong-token", timeout_seconds=10)
        try:
            client.generate(GenerationRequest("a parcel", "", 1, 7.5, 20, 256, 256, 1))
            raise AssertionError("expected GenerationError")
        except GenerationError as error:
            assert "token" in str(error)
    finally:
        server.shutdown()


def test_unreachable_service_gives_helpful_error():
    client = RemoteDiffusionClient("http://127.0.0.1:9", "t", timeout_seconds=2)
    try:
        client.generate(GenerationRequest("p", "", 1, 7.5, 20, 256, 256, 1))
        raise AssertionError("expected GenerationError")
    except GenerationError as error:
        assert "Colab" in str(error)
