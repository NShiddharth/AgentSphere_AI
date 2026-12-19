import unittest

from app.config import Config
from app.services.embedding_service import EmbeddingService, EmbeddingServiceError


class _FakeModel:
    def __init__(self, dimensions: int = Config.EMBEDDING_DIMENSIONS, fail: bool = False):
        self.dimensions = dimensions
        self.fail = fail
        self.calls: list[list[str]] = []

    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        if self.fail:
            raise RuntimeError("Simulated encode failure")
        self.calls.append(list(texts))
        return [[0.01 * (idx + 1)] * self.dimensions for idx, _ in enumerate(texts)]


class EmbeddingServiceTests(unittest.TestCase):
    def test_lazy_model_loading_only_initializes_on_first_embed(self):
        load_calls = []
        fake_model = _FakeModel()

        def loader(model_name, device):
            load_calls.append((model_name, device))
            return fake_model

        service = EmbeddingService(model_loader=loader)

        self.assertFalse(service.is_loaded)
        self.assertEqual(load_calls, [])

        vectors_first = service.embed_texts(["Chunk one", "Chunk two"])
        self.assertTrue(service.is_loaded)
        self.assertEqual(len(load_calls), 1)
        self.assertEqual(
            load_calls[0],
            (Config.EMBEDDING_MODEL_NAME, Config.EMBEDDING_DEVICE),
        )
        self.assertEqual(len(vectors_first), 2)
        self.assertEqual(len(vectors_first[0]), Config.EMBEDDING_DIMENSIONS)

        # Second call reuses the loaded model without reloading
        service.embed_texts(["Chunk three"])
        self.assertEqual(len(load_calls), 1)

    def test_rejects_empty_chunk_input(self):
        service = EmbeddingService(model_loader=lambda *_args: _FakeModel())

        with self.assertRaises(EmbeddingServiceError) as ctx:
            service.embed_texts([])
        self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(EmbeddingServiceError) as blank_ctx:
            service.embed_texts(["   "])
        self.assertEqual(blank_ctx.exception.status_code, 400)

    def test_handles_model_load_failure_with_503(self):
        def failing_loader(_model_name, _device):
            raise OSError("Model weights unavailable")

        service = EmbeddingService(model_loader=failing_loader)

        with self.assertRaises(EmbeddingServiceError) as ctx:
            service.embed_texts(["Test chunk"])

        self.assertEqual(ctx.exception.status_code, 503)
        self.assertFalse(service.is_loaded)

    def test_handles_encode_failure_and_dimension_mismatch(self):
        failing_service = EmbeddingService(
            model_loader=lambda *_args: _FakeModel(fail=True)
        )
        with self.assertRaises(EmbeddingServiceError) as encode_ctx:
            failing_service.embed_texts(["Test chunk"])
        self.assertEqual(encode_ctx.exception.status_code, 500)

        wrong_dim_service = EmbeddingService(
            expected_dimensions=384,
            model_loader=lambda *_args: _FakeModel(dimensions=128),
        )
        with self.assertRaises(EmbeddingServiceError) as dim_ctx:
            wrong_dim_service.embed_texts(["Test chunk"])
        self.assertEqual(dim_ctx.exception.status_code, 500)


if __name__ == "__main__":
    unittest.main()
