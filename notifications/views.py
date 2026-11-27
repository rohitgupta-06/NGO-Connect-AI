from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Notification


@login_required
def notification_list(request):
    """Show only the signed-in user's notifications."""
    notifications = Notification.objects.filter(user=request.user)
    unread_filter = request.GET.get('unread', '')
    if unread_filter == '1':
        notifications = notifications.filter(is_read=False)

    page_obj = Paginator(notifications, 20).get_page(request.GET.get('page'))
    return render(request, 'notifications/notification_list.html', {
        'page_obj': page_obj,
        'unread_filter': unread_filter,
        'unread_count': Notification.objects.filter(user=request.user, is_read=False).count(),
    })


@login_required
@require_POST
def open_notification(request, pk):
    """Mark a user's notification read, then follow its safe internal destination."""
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])

    destination = notification.link
    if destination and url_has_allowed_host_and_scheme(
        destination,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(destination)
    return redirect('notifications:list')


@login_required
@require_POST
def mark_all_read(request):
    updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, f'{updated} notification(s) marked as read.')
    return redirect('notifications:list')
