from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Rider
from django.core.mail import send_mail

@receiver(post_save, sender=Rider)
def rider_approved_email(sender, instance, created, **kwargs):
    if not created and instance.status == 'Approved':
        send_mail(
            subject='Rider Approved',
            message='Congratulations! You are approved to deliver food.',
            from_email='your_email@gmail.com',
            recipient_list=[instance.email],
        )