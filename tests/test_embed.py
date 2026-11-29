from ingest.embed import E5Embedder


class FakeModel:
    """Stands in for SentenceTransformer so tests don't download a 1 GB model."""

    def __init__(self):
        self.calls = []

    def encode(self, texts, **kwargs):
        self.calls.append((list(texts), kwargs))
        return [[float(len(text)), 0.5] for text in texts]


def test_passages_get_passage_prefix_and_are_normalized():
    model = FakeModel()
    vectors = E5Embedder("unused", model=model).embed_passages(["a rule", "another"])
    texts, kwargs = model.calls[0]
    assert texts == ["passage: a rule", "passage: another"]
    assert kwargs["normalize_embeddings"] is True
    assert len(vectors) == 2


def test_query_gets_query_prefix_and_returns_one_vector():
    model = FakeModel()
    vector = E5Embedder("unused", model=model).embed_query("hvor mange eksamensforsøg?")
    assert model.calls[0][0] == ["query: hvor mange eksamensforsøg?"]
    assert vector == [float(len("query: hvor mange eksamensforsøg?")), 0.5]


def test_vectors_are_plain_python_floats():
    vector = E5Embedder("unused", model=FakeModel()).embed_query("x")
    assert all(type(x) is float for x in vector)
