from django import forms
from .models import Post, Comment, Story

class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ['caption', 'location']
        widgets = {
            'caption': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Write a caption...'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Add a location'}),
        }

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['text']
        widgets = {
            'text': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Add a comment...'}),
        }

class StoryForm(forms.ModelForm):
    class Meta:
        model = Story
        fields = ['file']
        widgets = {
            'file': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            file_type = file.content_type.split('/')[0]
            if file_type not in ['image', 'video']:
                raise forms.ValidationError('Unsupported file type. Please upload an image or video.')
        return file

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('file'):
            instance.file_type = self.cleaned_data.get('file').content_type.split('/')[0]
        if commit:
            instance.save()
        return instance
