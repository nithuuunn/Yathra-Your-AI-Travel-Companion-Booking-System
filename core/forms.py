# core/forms.py

from django import forms
from .models import Review

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            # Hidden input for rating, we will use JS to fill it with stars
            'rating': forms.HiddenInput(attrs={'id': 'rating-value'}),
            # Textarea for comment with a placeholder
            'comment': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Type your comment...'}),
        }