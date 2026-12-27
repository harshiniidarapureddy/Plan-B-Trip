from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError


class SignupForm(UserCreationForm):
    @staticmethod
    def duplicate_error():
        return ValidationError(
            "This username is taken. Log in if it's yours, or choose another name.",
            code="taken",
        )

    def clean_username(self):
        name = self.cleaned_data["username"]
        if self._meta.model.objects.filter(username__iexact=name).exists():
            raise self.duplicate_error()
        return name


class TripLoginForm(AuthenticationForm):
    def clean_username(self):
        name = self.cleaned_data["username"]
        # Preserve exact spelling when older accounts differ only by case.
        matches = list(get_user_model().objects.filter(
            username__iexact=name
        ).values_list("username", flat=True)[:2])
        return matches[0] if len(matches) == 1 else name
