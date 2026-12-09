"""Runner readiness (Step 2): pytest runs, the app imports and the test database answers."""

from sqlalchemy import Engine, text


def test_app_package_imports() -> None:
    import app

    assert app.__doc__


def test_test_database_answers_on_clean_schema(clean_schema: Engine) -> None:
    with clean_schema.connect() as conn:
        assert conn.execute(text("select 1")).scalar_one() == 1
