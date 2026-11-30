from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """20 résultats par page ; ?page_size=N (max 200) pour remplir une liste déroulante."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 200
