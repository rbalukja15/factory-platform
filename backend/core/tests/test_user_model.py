from django.contrib.auth import get_user_model


def test_custom_user_model_is_in_place() -> None:
    # Swapping AUTH_USER_MODEL after the first migrate is not supported by Django,
    # so the custom model exists from the start; M1-2 adds email login and roles.
    assert get_user_model()._meta.label == "core.User"
