import pytest

from apps.accounts.models import User


@pytest.mark.django_db
def test_create_user_normalizes_email() -> None:
    user = User.objects.create_user(email="Person@EXAMPLE.COM", password="test-password")

    assert user.email == "person@example.com"
    assert user.check_password("test-password")
    assert not user.is_staff


@pytest.mark.django_db
def test_create_user_requires_email() -> None:
    with pytest.raises(ValueError, match="email address is required"):
        User.objects.create_user(email="", password="test-password")


@pytest.mark.django_db
def test_create_superuser_sets_required_flags() -> None:
    user = User.objects.create_superuser(email="admin@example.com", password="test-password")

    assert user.is_staff
    assert user.is_superuser
    assert user.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("is_staff", "is_staff=True"),
        ("is_superuser", "is_superuser=True"),
    ],
)
def test_create_superuser_rejects_missing_required_flag(field: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        User.objects.create_superuser(
            email="admin@example.com",
            password="test-password",
            **{field: False},
        )


@pytest.mark.django_db
def test_user_string_prefers_display_name() -> None:
    named_user = User.objects.create_user(email="named@example.com", display_name="Alex Smith")
    unnamed_user = User.objects.create_user(email="unnamed@example.com")

    assert str(named_user) == "Alex Smith"
    assert str(unnamed_user) == "unnamed@example.com"
