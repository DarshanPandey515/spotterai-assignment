from django.http import JsonResponse
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from route_weather.errors import InvalidInput, ProviderFailure, RequestTimeout
from rest_framework.views import exception_handler as drf_exception_handler


def error_body(code, message, fields=None):
    return {"error": {"code": code, "message": message, "fields": fields or {}}}


def exception_handler(exc, context):
    if isinstance(exc, (InvalidInput, ProviderFailure, RequestTimeout)):
        status = (
            400
            if isinstance(exc, InvalidInput)
            else 504
            if isinstance(exc, RequestTimeout)
            else 502
        )
        return Response(error_body(exc.code, exc.message, exc.fields), status=status)
    response = drf_exception_handler(exc, context)
    if response is None:
        return Response(
            error_body("internal_error", "The request could not be completed."),
            status=500,
        )
    if isinstance(exc, ValidationError):
        fields = (
            response.data
            if isinstance(response.data, dict)
            else {"non_field_errors": response.data}
        )
        response.data = error_body(
            "invalid_input", "The request contains invalid values.", fields
        )
    else:
        response.data = error_body(
            getattr(exc, "default_code", "request_error"),
            str(response.data.get("detail", "Request failed.")),
        )
    return response


def bad_request(request, exception):
    return JsonResponse(error_body("invalid_request", "Invalid request."), status=400)


def not_found(request, exception):
    return JsonResponse(error_body("not_found", "Endpoint not found."), status=404)


def server_error(request):
    return JsonResponse(
        error_body("internal_error", "The request could not be completed."), status=500
    )
