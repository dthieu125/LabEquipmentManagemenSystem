from rest_framework.pagination import PageNumberPagination


class ConfigurablePageNumberPagination(PageNumberPagination):
    """Bounded client-selectable pagination for dense inventory screens."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200
