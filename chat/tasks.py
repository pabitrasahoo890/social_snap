from celery import shared_task
from PIL import Image
import io
from django.core.files.base import ContentFile

@shared_task
def optimize_image(file_path, original_name):
    try:
        with open(file_path, 'rb') as f:
            img = Image.open(f)
            # Convert to RGB if necessary (e.g., for PNGs with alpha channel)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")

            # Resize image for web (e.g., max width 800px, maintain aspect ratio)
            max_size = (800, 800)
            img.thumbnail(max_size, Image.LANCZOS)

            # Save to a BytesIO object
            img_io = io.BytesIO()
            img.save(img_io, format='JPEG', quality=70) # Compress as JPEG
            img_file = ContentFile(img_io.getvalue(), name=original_name.split('.')[0] + '.jpeg')
            
            # Overwrite the original file with the optimized one
            with open(file_path, 'wb') as dest_f:
                dest_f.write(img_file.read())
            
            return file_path
    except Exception as e:
        # Handle exceptions, maybe log them
        print(f"Error optimizing image: {e}")
        return None