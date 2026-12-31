import django
from django.contrib.admin import ModelAdmin, site
from django.contrib.admin.utils import get_fields_from_path
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import path
from django.utils.translation import override

from rangefilter.filters import DateTimeRangeFilter

from .models import RangeModelDT

urlpatterns = [path("admin/", site.urls)]


@override_settings(ROOT_URLCONF=__name__)
class DateFilterTemplateTests(SimpleTestCase):
    def test_shortcut_positioning(self):
        model_admin = ModelAdmin(RangeModelDT, site)
        field = get_fields_from_path(RangeModelDT, "created_at")[0]
        for language, calendar, clock in (("ar", "180px", "110px"), ("en", "-16em", "-8em")):
            with self.subTest(language=language), override(language):
                spec = DateTimeRangeFilter(
                    field, RequestFactory().get("/"), {}, RangeModelDT, model_admin, field.name
                )
                html = render_to_string(spec.template, {"spec": spec})
                if django.VERSION >= (6, 1):
                    self.assertRegex(
                        html,
                        r"dialog\.calendarbox,\s*dialog\.clockbox\s*\{[^}]*inset:\s*0 !important",
                    )
                else:
                    self.assertRegex(html, r"\.calendarbox\s*\{[^}]*margin-left:\s*" + calendar)
                    self.assertRegex(html, r"\.clockbox\s*\{[^}]*margin-left:\s*" + clock)
