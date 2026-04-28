from functools import wraps

from django.shortcuts import redirect


def redirect_if_logged_in(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_superuser:
            return redirect('admin_panel')
        if request.session.get('customer_id'):
            return redirect('landing')
        return view_func(request, *args, **kwargs)

    return wrapper


def noentry_order(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.session.get('customer_id'):
            return view_func(request, *args, **kwargs)
        return redirect('login')

    return wrapper
