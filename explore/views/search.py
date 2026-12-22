from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


def home(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/home.html')


def search(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/search.html')