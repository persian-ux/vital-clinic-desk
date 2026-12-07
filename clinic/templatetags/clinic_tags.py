from django import template

register = template.Library()


@register.filter
def active_path(path, url):
    return path == url if url == "/" else path.startswith(url)


@register.filter
def initials(value):
    return "".join(x[0] for x in str(value).split()[:2]).upper()


@register.filter
def human(value):
    return str(value).replace("_", " ").title()


@register.simple_tag(takes_context=True)
def page_url(context, number):
    query = context["request"].GET.copy()
    query["page"] = str(number)
    return "?" + query.urlencode()


@register.filter
def branch_time(value, tz):
    from zoneinfo import ZoneInfo

    return value.astimezone(ZoneInfo(tz))
