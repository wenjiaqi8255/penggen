def test_existing_modules_importable():
    from src.config_loader import ConfigLoader
    from src.comment_processor import CommentProcessor
    assert ConfigLoader is not None
    assert CommentProcessor is not None
