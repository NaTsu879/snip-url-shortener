from django import forms


class ShortenForm(forms.Form):
    """Used when JavaScript is off: the home page form posts normally instead of via fetch()."""

    url = forms.CharField(
        max_length=2048,
        widget=forms.URLInput(attrs={"placeholder": "Paste a long link, e.g. https://example.com/very/long/path",
                                     "autocomplete": "off", "required": True}),
    )
    alias = forms.CharField(
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "my-portfolio", "pattern": "[A-Za-z0-9-]{3,30}",
                                      "autocomplete": "off"}),
    )
    title = forms.CharField(max_length=200, required=False, widget=forms.TextInput(attrs={"placeholder": "Optional label"}))
    expires_at = forms.DateTimeField(
        required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
