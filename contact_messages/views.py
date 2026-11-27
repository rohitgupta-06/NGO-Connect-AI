from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactMessageForm


def contact_page(request):
    if request.method == 'POST':
        form = ContactMessageForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Your message was submitted successfully. This demo site stores messages for administrators; it does not send email.',
            )
            return redirect('contact')
    else:
        form = ContactMessageForm()

    return render(request, 'contact.html', {'form': form})
