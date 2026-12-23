# -*- coding: utf-8 -*-

import datetime

try:
    import pytz
except ImportError:
    pytz = None

from unittest import skipIf, skipUnless

import django
from django.contrib.admin import ModelAdmin, site
from django.contrib.admin.views.main import ChangeList
from django.contrib.auth.models import User
from django.contrib.staticfiles.storage import staticfiles_storage
from django.test import RequestFactory, TestCase
from django.test.utils import override_settings
from django.utils import timezone
from django.utils.encoding import force_str

from rangefilter.filters import (
    DateRangeFilter,
    DateRangeQuickSelectListFilter,
    DateTimeRangeFilter,
    DateTimeRangeQuickSelectListFilter,
    DateTimeRangeQuickSelectListFilterBuilder,
    NumericRangeFilter,
    OnceCallMedia,
)
from rangefilter.templatetags.rangefilter_compat import static

from .models import (
    RangeModelD,
    RangeModelDNull,
    RangeModelDT,
    RangeModelDTNull,
    RangeModelFloat,
)


class RangeModelDTAdmin(ModelAdmin):
    list_filter = (("created_at", DateRangeFilter),)
    ordering = ("-id",)


class RangeModelDAdmin(ModelAdmin):
    list_filter = (("created_at", DateRangeFilter),)
    ordering = ("-id",)


class RangeModelDTTimeAdmin(ModelAdmin):
    list_filter = (("created_at", DateTimeRangeFilter),)
    ordering = ("-id",)


class RangeModelDTimeAdmin(ModelAdmin):
    list_filter = (("created_at", DateTimeRangeFilter),)
    ordering = ("-id",)


class RangeModelFloatAdmin(ModelAdmin):
    list_filter = (("float_value", NumericRangeFilter),)
    ordering = ("-id",)


class RangeModelDQuickSelectAdmin(ModelAdmin):
    list_filter = (("created_at", DateRangeQuickSelectListFilter),)
    ordering = ("-id",)


class RangeModelDTQuickSelectAdmin(ModelAdmin):
    list_filter = (("created_at", DateTimeRangeQuickSelectListFilter),)
    ordering = ("-id",)


class RangeModelDTQuickSelectBuilderAdmin(ModelAdmin):
    list_filter = (("created_at", DateTimeRangeQuickSelectListFilterBuilder(title="foo bar")),)
    ordering = ("-id",)


class RangeModelDNullQuickSelectAdmin(ModelAdmin):
    list_filter = (("created_at", DateRangeQuickSelectListFilter),)
    ordering = ("-id",)


class RangeModelDTNullQuickSelectAdmin(ModelAdmin):
    list_filter = (("created_at", DateTimeRangeQuickSelectListFilter),)
    ordering = ("-id",)


def select_by(dictlist):
    return list(dictlist)[0]


class DateFuncTestCase(TestCase):
    @skipIf(pytz is None, "install pytz")
    def test_make_dt_aware_without_pytz(self):
        with override_settings(USE_TZ=False):
            now = datetime.datetime.now()
            date = DateRangeFilter.make_dt_aware(now, pytz.utc)

            self.assertEqual(date.tzinfo, None)
            self.assertTrue(timezone.is_naive(date))

    @skipIf(pytz is None, "install pytz")
    @skipIf(django.VERSION >= (4, 0, 0), "pytz not django >= 4")
    def test_make_dt_aware_with_pytz(self):
        local_tz = timezone.get_current_timezone()
        now = datetime.datetime.now()
        date = DateRangeFilter.make_dt_aware(now, local_tz)

        self.assertEqual(date.tzinfo.zone, local_tz.zone)
        self.assertTrue(timezone.is_aware(date))

        now = timezone.now()
        date = DateRangeFilter.make_dt_aware(now, local_tz)
        self.assertEqual(date.tzinfo.zone, local_tz.zone)
        self.assertTrue(timezone.is_aware(date))

    @skipIf(django.VERSION < (4, 0, 0), "timezone django < 4")
    def test_make_dt_aware(self):
        local_tz = timezone.get_current_timezone()
        now = datetime.datetime.now()
        date = DateRangeFilter.make_dt_aware(now, local_tz)

        self.assertEqual(date.tzinfo, local_tz)
        self.assertTrue(timezone.is_aware(date))

        now = timezone.now()
        date = DateRangeFilter.make_dt_aware(now, local_tz)
        self.assertEqual(date.tzinfo, local_tz)
        self.assertTrue(timezone.is_aware(date))


class DateRangeFilterTestCase(TestCase):
    def setUp(self):
        self.today = datetime.date.today()
        self.tomorrow = self.today + datetime.timedelta(days=1)
        self.one_week_ago = self.today - datetime.timedelta(days=7)

        self.django_book = RangeModelDT.objects.create(created_at=timezone.now())
        self.djangonaut_book = RangeModelDT.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.django_book_date = RangeModelD.objects.create(created_at=timezone.now())
        self.djangonaut_book_date = RangeModelD.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.username = "foo"
        self.email = "bar@foo.com"
        self.password = "top_secret"
        self.user = User.objects.create_user(self.username, self.email, self.password)

    def get_changelist(self, request, model, modeladmin):
        if getattr(modeladmin, "get_changelist_instance", None):
            return modeladmin.get_changelist_instance(request)

        return ChangeList(
            request,
            model,
            modeladmin.list_display,
            modeladmin.list_display_links,
            modeladmin.list_filter,
            modeladmin.date_hierarchy,
            modeladmin.search_fields,
            modeladmin.list_select_related,
            modeladmin.list_per_page,
            modeladmin.list_max_show_all,
            modeladmin.list_editable,
            modeladmin,
        )

    def test_datefilter(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datefilter_filtered(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.today,
                "created_at__range__lte": self.tomorrow,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datefilter_with_default(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_default = lambda func: [  # pylint: disable=W0201
            self.today,
            self.tomorrow,
        ]

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")
        self.assertEqual(filterspec.default_gte, self.today)
        self.assertEqual(filterspec.default_lte, self.tomorrow)

    def test_datefilter_filtered_with_one_params(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTAdmin(RangeModelDT, site)

        request = request_factory.get("/", {"created_at__range__gte": self.today})
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datefilter_filtered_datefield(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDAdmin(RangeModelD, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelD, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book_date])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def get_datefield_range_in_timezone(self, timezone_name, date_value_gte, date_value_lte):
        request_factory = RequestFactory()
        modeladmin = RangeModelDAdmin(RangeModelD, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": date_value_gte,
                "created_at__range__lte": date_value_lte,
            },
        )
        request.user = self.user

        with timezone.override(timezone_name):
            changelist = self.get_changelist(request, RangeModelD, modeladmin)
            return list(changelist.get_queryset(request))

    def test_datefilter_filtered_datefield_behind_utc(self):
        RangeModelD.objects.create(created_at=datetime.date(2024, 10, 23))
        filtered_day = RangeModelD.objects.create(created_at=datetime.date(2024, 10, 24))
        RangeModelD.objects.create(created_at=datetime.date(2024, 10, 25))

        queryset = self.get_datefield_range_in_timezone(
            "America/New_York", datetime.date(2024, 10, 24), datetime.date(2024, 10, 24)
        )

        self.assertEqual(queryset, [filtered_day])

    def test_datefilter_filtered_datefield_ahead_of_utc(self):
        RangeModelD.objects.create(created_at=datetime.date(2024, 10, 23))
        filtered_day = RangeModelD.objects.create(created_at=datetime.date(2024, 10, 24))
        RangeModelD.objects.create(created_at=datetime.date(2024, 10, 25))

        queryset = self.get_datefield_range_in_timezone(
            "Asia/Yekaterinburg", datetime.date(2024, 10, 24), datetime.date(2024, 10, 24)
        )

        self.assertEqual(queryset, [filtered_day])

    def test_datefilter_filtered_datetimefield_keeps_current_timezone(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTAdmin(RangeModelDT, site)
        new_york_late_evening = RangeModelDT.objects.create(
            created_at=datetime.datetime(2024, 10, 25, 2, 0, tzinfo=datetime.timezone.utc)
        )
        RangeModelDT.objects.create(
            created_at=datetime.datetime(2024, 10, 25, 14, 0, tzinfo=datetime.timezone.utc)
        )

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": datetime.date(2024, 10, 24),
                "created_at__range__lte": datetime.date(2024, 10, 24),
            },
        )
        request.user = self.user

        with timezone.override("America/New_York"):
            changelist = self.get_changelist(request, RangeModelDT, modeladmin)
            queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [new_york_late_evening])


class NumericRangeFilterTestCase(TestCase):
    def setUp(self):
        self.django_book = RangeModelFloat.objects.create(float_value=1)
        self.djangonaut_book = RangeModelFloat.objects.create(float_value=10)

        self.username = "foo"
        self.email = "bar@foo.com"
        self.password = "top_secret"
        self.user = User.objects.create_user(self.username, self.email, self.password)

    def get_changelist(self, request, model, modeladmin):
        if getattr(modeladmin, "get_changelist_instance", None):
            return modeladmin.get_changelist_instance(request)

        return ChangeList(
            request,
            model,
            modeladmin.list_display,
            modeladmin.list_display_links,
            modeladmin.list_filter,
            modeladmin.date_hierarchy,
            modeladmin.search_fields,
            modeladmin.list_select_related,
            modeladmin.list_per_page,
            modeladmin.list_max_show_all,
            modeladmin.list_editable,
            modeladmin,
        )

    def test_numericfilter(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelFloatAdmin(RangeModelFloat, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelFloat, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "float value")

    def test_numericfilter_filtered(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelFloatAdmin(RangeModelFloat, site)

        request = request_factory.get(
            "/",
            {
                "float_value__range__gte": 1,
                "float_value__range__lte": 5.5,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelFloat, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "float value")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "float-value")

    def test_numericfilter_with_default(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelFloatAdmin(RangeModelFloat, site)
        modeladmin.get_rangefilter_float_value_default = lambda r: [  # pylint: disable=W0201
            1,
            20,
        ]

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelFloat, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "float value")
        self.assertEqual(filterspec.default_gte, 1)
        self.assertEqual(filterspec.default_lte, 20)

    def test_numericfilter_filtered_with_one_params(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelFloatAdmin(RangeModelFloat, site)

        request = request_factory.get(
            "/",
            {
                "float_value__range__lte": 5,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelFloat, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "float value")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "float-value")

    def test_numericfilter_custom_title(self):
        request_factory = RequestFactory()
        custom_title = "foo bar"
        modeladmin = RangeModelFloatAdmin(RangeModelFloat, site)
        modeladmin.get_rangefilter_float_value_title = (  # pylint: disable=W0201
            lambda r, f: custom_title
        )

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelFloat, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), custom_title)


class DateTimeRangeFilterTestCase(TestCase):
    def setUp(self):
        self.today = datetime.date.today()
        self.max_time = datetime.datetime.combine(timezone.now(), datetime.time.max).time()
        self.min_time = datetime.datetime.combine(timezone.now(), datetime.time.min).time()
        self.tomorrow = self.today + datetime.timedelta(days=1)
        self.one_week_ago = self.today - datetime.timedelta(days=7)

        self.django_book = RangeModelDT.objects.create(created_at=timezone.now())
        self.djangonaut_book = RangeModelDT.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.django_book_date = RangeModelD.objects.create(created_at=timezone.now())
        self.djangonaut_book_date = RangeModelD.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.username = "foo"
        self.email = "bar@foo.com"
        self.password = "top_secret"
        self.user = User.objects.create_user(self.username, self.email, self.password)

    def get_changelist(self, request, model, modeladmin):
        if getattr(modeladmin, "get_changelist_instance", None):
            return modeladmin.get_changelist_instance(request)

        return ChangeList(
            request,
            model,
            modeladmin.list_display,
            modeladmin.list_display_links,
            modeladmin.list_filter,
            modeladmin.date_hierarchy,
            modeladmin.search_fields,
            modeladmin.list_select_related,
            modeladmin.list_per_page,
            modeladmin.list_max_show_all,
            modeladmin.list_editable,
            modeladmin,
        )

    def test_datetimefilter(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTTimeAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_filtered(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTTimeAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": self.min_time,
                "created_at__range__lte_0": self.tomorrow,
                "created_at__range__lte_1": self.max_time,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datetimefilter_with_default(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTTimeAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_default = lambda r: [  # pylint: disable=W0201
            self.today,
            self.tomorrow,
        ]

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")
        self.assertEqual(filterspec.default_gte, self.today)
        self.assertEqual(filterspec.default_lte, self.tomorrow)

    def test_datetimefilter_filtered_with_one_params(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTTimeAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": self.min_time,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datetimefilter_custom_title(self):
        request_factory = RequestFactory()
        custom_title = "foo bar"
        modeladmin = RangeModelDTTimeAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_title = (  # pylint: disable=W0201
            lambda r, f: custom_title
        )

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), custom_title)


class TemplateTagsTestCase(TestCase):
    @override_settings(STATIC_URL="/test/")
    def test_returns_static_path_to_asset_when_staticfiles_app_is_not_installed(self):
        self.assertEqual(static("path"), "/test/path")

    def test_returns_static_path_to_asset_when_staticfiles_app_is_installed(self):
        with self.modify_settings(
            INSTALLED_APPS={
                "append": "django.contrib.staticfiles",
            }
        ):
            old_url = staticfiles_storage.base_url
            staticfiles_storage.base_url = "/test/"
            try:
                self.assertEqual(static("path"), "/test/path")
            finally:
                staticfiles_storage.base_url = old_url


class OnceCallMediaTestCase(TestCase):
    def setUp(self):
        self.media = OnceCallMedia()

    def test_str(self):
        self.assertEqual(
            str(self.media),
            "['/static/admin/js/calendar.js', '/static/admin/js/admin/DateTimeShortcuts.js']",
        )

    def test_repr(self):
        self.assertEqual(
            repr(self.media),
            "OnceCallMedia(js=['/static/admin/js/calendar.js', '/static/admin/js/admin/DateTimeShortcuts.js'])",
        )

    def test_call(self):
        self.assertFalse(self.media._is_rendered)  # pylint: disable=protected-access
        self.assertNotEqual(self.media(), [])
        self.assertTrue(self.media._is_rendered)  # pylint: disable=protected-access
        self.assertEqual(self.media(), [])


class DateRangeQuickSelectListFilterTestCase(TestCase):
    def setUp(self):
        self.today = datetime.date.today()
        self.tomorrow = self.today + datetime.timedelta(days=1)
        self.one_week_ago = self.today - datetime.timedelta(days=7)
        self.month_start = self.today.replace(day=1)
        self.year_start = self.today.replace(month=1, day=1)

        self.django_book = RangeModelDT.objects.create(created_at=timezone.now())
        self.djangonaut_book = RangeModelDT.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.django_book_date = RangeModelD.objects.create(created_at=timezone.now())
        self.djangonaut_book_date = RangeModelD.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.username = "foo"
        self.email = "bar@foo.com"
        self.password = "top_secret"
        self.user = User.objects.create_user(self.username, self.email, self.password)

    def get_changelist(self, request, model, modeladmin):
        if getattr(modeladmin, "get_changelist_instance", None):
            return modeladmin.get_changelist_instance(request)

        return ChangeList(
            request,
            model,
            modeladmin.list_display,
            modeladmin.list_display_links,
            modeladmin.list_filter,
            modeladmin.date_hierarchy,
            modeladmin.search_fields,
            modeladmin.list_select_related,
            modeladmin.list_per_page,
            modeladmin.list_max_show_all,
            modeladmin.list_editable,
            modeladmin,
        )

    def test_datefilter(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datefilter_filtered(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.today,
                "created_at__range__lte": self.tomorrow,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datefilter_with_default(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_default = lambda func: [  # pylint: disable=W0201
            self.today,
            self.tomorrow,
        ]

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")
        self.assertEqual(filterspec.default_gte, self.today)
        self.assertEqual(filterspec.default_lte, self.tomorrow)

    def test_datefilter_filtered_with_one_params(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/", {"created_at__range__gte": self.today})
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datefilter_filtered_datefield(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelD, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelD, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book_date])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datetimefilter_quick_select_today(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        today_choice = choices[2]
        self.assertEqual(today_choice["display"], "Today")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.today,
                "created_at__range__lte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_past_7_days(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        past_7_choice = choices[3]
        self.assertEqual(past_7_choice["display"], "Past 7 days")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.one_week_ago,
                "created_at__range__lte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_this_month(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        this_month_choice = choices[4]
        self.assertEqual(this_month_choice["display"], "This month")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.month_start,
                "created_at__range__lte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        expected = (
            [self.djangonaut_book, self.django_book]
            if self.one_week_ago.month == self.today.month
            else [self.django_book]
        )
        self.assertEqual(list(queryset), expected)
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_this_year(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        this_year_choice = choices[5]
        self.assertEqual(this_year_choice["display"], "This year")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte": self.year_start,
                "created_at__range__lte": self.today,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")


class DateTimeRangeQuickSelectListFilterTestCase(TestCase):
    def setUp(self):
        self.today = datetime.date.today()
        self.max_time = datetime.datetime.combine(timezone.now(), datetime.time.max).time()
        self.min_time = datetime.datetime.combine(timezone.now(), datetime.time.min).time()
        self.tomorrow = self.today + datetime.timedelta(days=1)
        self.one_week_ago = self.today - datetime.timedelta(days=7)
        self.month_start = self.today.replace(day=1)
        self.year_start = self.today.replace(month=1, day=1)

        self.django_book = RangeModelDT.objects.create(created_at=timezone.now())
        self.djangonaut_book = RangeModelDT.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.django_book_date = RangeModelD.objects.create(created_at=timezone.now())
        self.djangonaut_book_date = RangeModelD.objects.create(
            created_at=timezone.now() - datetime.timedelta(days=7)
        )

        self.username = "foo"
        self.email = "bar@foo.com"
        self.password = "top_secret"
        self.user = User.objects.create_user(self.username, self.email, self.password)

    def get_changelist(self, request, model, modeladmin):
        if getattr(modeladmin, "get_changelist_instance", None):
            return modeladmin.get_changelist_instance(request)

        return ChangeList(
            request,
            model,
            modeladmin.list_display,
            modeladmin.list_display_links,
            modeladmin.list_filter,
            modeladmin.date_hierarchy,
            modeladmin.search_fields,
            modeladmin.list_select_related,
            modeladmin.list_per_page,
            modeladmin.list_max_show_all,
            modeladmin.list_editable,
            modeladmin,
        )

    def test_datetimefilter(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_filtered(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": self.min_time,
                "created_at__range__lte_0": self.tomorrow,
                "created_at__range__lte_1": self.max_time,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datetimefilter_with_default(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_default = lambda r: [  # pylint: disable=W0201
            self.today,
            self.tomorrow,
        ]

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")
        self.assertEqual(filterspec.default_gte, self.today)
        self.assertEqual(filterspec.default_lte, self.tomorrow)

    def test_datetimefilter_filtered_with_one_params(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": self.min_time,
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

        choice = select_by(filterspec.choices(changelist))
        self.assertEqual(choice["query_string"], "?")
        self.assertEqual(choice["system_name"], "created-at")

    def test_datetimefilter_custom_title(self):
        request_factory = RequestFactory()
        custom_title = "foo bar"
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_title = (  # pylint: disable=W0201
            lambda r, f: custom_title
        )

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), custom_title)

    def test_datetimefilter_custom_title__builder(self):
        request_factory = RequestFactory()
        custom_title = "foo bar"
        modeladmin = RangeModelDTQuickSelectBuilderAdmin(RangeModelDT, site)
        modeladmin.get_rangefilter_created_at_title = (  # pylint: disable=W0201
            lambda r, f: custom_title
        )

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)

        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), custom_title)

    def test_datetimefilter_quick_select_today(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        today_choice = choices[2]
        self.assertEqual(today_choice["display"], "Today")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": "00:00:00",
                "created_at__range__lte_0": self.today,
                "created_at__range__lte_1": "23:59:59.999999",
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_past_7_days(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        past_7_choice = choices[3]
        self.assertEqual(past_7_choice["display"], "Past 7 days")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.one_week_ago,
                "created_at__range__gte_1": "00:00:00",
                "created_at__range__lte_0": self.today,
                "created_at__range__lte_1": "23:59:59.999999",
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_this_month(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        this_month_choice = choices[4]
        self.assertEqual(this_month_choice["display"], "This month")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.month_start,
                "created_at__range__gte_1": "00:00:00",
                "created_at__range__lte_0": self.today,
                "created_at__range__lte_1": "23:59:59.999999",
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        expected = (
            [self.djangonaut_book, self.django_book]
            if self.one_week_ago.month == self.today.month
            else [self.django_book]
        )
        self.assertEqual(list(queryset), expected)
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")

    def test_datetimefilter_quick_select_this_year(self):
        request_factory = RequestFactory()
        modeladmin = RangeModelDTQuickSelectAdmin(RangeModelDT, site)

        request = request_factory.get("/")
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        filterspec = changelist.get_filters(request)[0][0]

        choices = list(filterspec.choices(changelist))
        this_year_choice = choices[5]
        self.assertEqual(this_year_choice["display"], "This year")

        request = request_factory.get(
            "/",
            {
                "created_at__range__gte_0": self.year_start,
                "created_at__range__gte_1": "00:00:00",
                "created_at__range__lte_0": self.today,
                "created_at__range__lte_1": "23:59:59.999999",
            },
        )
        request.user = self.user

        changelist = self.get_changelist(request, RangeModelDT, modeladmin)
        queryset = changelist.get_queryset(request)

        self.assertEqual(list(queryset), [self.djangonaut_book, self.django_book])
        filterspec = changelist.get_filters(request)[0][0]
        self.assertEqual(force_str(filterspec.title), "created at")


@skipUnless(django.VERSION >= (5, 0), "Admin facets require Django >= 5.0")
class QuickSelectFacetsTestCase(TestCase):
    def setUp(self):
        self.today = datetime.date.today()
        self.tomorrow = self.today + datetime.timedelta(days=1)
        self.min_time = datetime.time.min
        self.max_time = datetime.datetime.combine(timezone.now(), datetime.time.max).time()

        RangeModelDT.objects.create(created_at=timezone.now())
        RangeModelDT.objects.create(created_at=timezone.now() - datetime.timedelta(days=30))

        RangeModelD.objects.create(created_at=self.today)
        RangeModelD.objects.create(created_at=self.today - datetime.timedelta(days=30))

        RangeModelDTNull.objects.create(created_at=timezone.now())
        RangeModelDTNull.objects.create(created_at=None)

        RangeModelDNull.objects.create(created_at=self.today)
        RangeModelDNull.objects.create(created_at=None)

        self.user = User.objects.create_user("foo", "bar@foo.com", "top_secret")

    def _displays(self, request, modeladmin):
        request.user = self.user
        changelist = modeladmin.get_changelist_instance(request)
        filterspec = changelist.get_filters(request)[0][0]
        return [
            choice["display"] for choice in filterspec.choices(changelist) if "display" in choice
        ]

    def test_date_quick_select_facets_with_active_range(self):
        request = RequestFactory().get(
            "/",
            {
                "_facets": "",
                "created_at__range__gte": self.today,
                "created_at__range__lte": self.tomorrow,
            },
        )
        displays = self._displays(request, RangeModelDQuickSelectAdmin(RangeModelD, site))
        self.assertIn("Any date (2)", displays)
        self.assertIn("Today (1)", displays)

    def test_datetime_quick_select_facets_with_active_range(self):
        request = RequestFactory().get(
            "/",
            {
                "_facets": "",
                "created_at__range__gte_0": self.today,
                "created_at__range__gte_1": self.min_time,
                "created_at__range__lte_0": self.tomorrow,
                "created_at__range__lte_1": self.max_time,
            },
        )
        displays = self._displays(request, RangeModelDTQuickSelectAdmin(RangeModelDT, site))
        self.assertIn("Any date (2)", displays)
        self.assertIn("Today (1)", displays)

    def test_date_quick_select_facets_without_active_range(self):
        request = RequestFactory().get("/", {"_facets": ""})
        displays = self._displays(request, RangeModelDQuickSelectAdmin(RangeModelD, site))
        self.assertIn("Any date (2)", displays)

    def test_date_quick_select_facets_nullable_isnull_links(self):
        request = RequestFactory().get("/", {"_facets": ""})
        displays = self._displays(request, RangeModelDNullQuickSelectAdmin(RangeModelDNull, site))
        self.assertIn("Any date (2)", displays)
        self.assertIn("No date (1)", displays)
        self.assertIn("Has date (1)", displays)

    def test_datetime_quick_select_facets_nullable_isnull_links(self):
        request = RequestFactory().get("/", {"_facets": ""})
        displays = self._displays(request, RangeModelDTNullQuickSelectAdmin(RangeModelDTNull, site))
        self.assertIn("Any date (2)", displays)
        self.assertIn("No date (1)", displays)
        self.assertIn("Has date (1)", displays)

    def test_multiple_range_filters_render_shared_assets_once_per_request(self):
        from types import ModuleType

        from django.contrib.admin.templatetags.admin_list import admin_list_filter
        from django.urls import path

        class TwoDateRangeAdmin(ModelAdmin):
            list_filter = (
                ("created_at", DateRangeFilter),
                ("created_at", DateTimeRangeFilter),
            )
            ordering = ("-id",)

        urlconf = ModuleType("rangefilter_test_urlconf")
        urlconf.urlpatterns = [path("admin/", site.urls)]
        modeladmin = TwoDateRangeAdmin(RangeModelDT, site)

        with override_settings(ROOT_URLCONF=urlconf):
            request1 = RequestFactory().get("/")
            request1.user = self.user
            cl1 = modeladmin.get_changelist_instance(request1)
            specs1 = cl1.get_filters(request1)[0]
            self.assertEqual(len(specs1), 2)
            rendered1 = "".join(admin_list_filter(cl1, spec) for spec in specs1)

            self.assertEqual(rendered1.count("admin/css/widgets.css"), 1)
            self.assertEqual(rendered1.count("admin/jsi18n/"), 1)
            self.assertEqual(rendered1.count("function embedScript(url)"), 1)
            self.assertEqual(rendered1.count('<div class="admindatefilter">'), 2)

            # A distinct request still renders the shared assets once (no cross-request leak).
            request2 = RequestFactory().get("/")
            request2.user = self.user
            cl2 = modeladmin.get_changelist_instance(request2)
            specs2 = cl2.get_filters(request2)[0]
            rendered2 = "".join(admin_list_filter(cl2, spec) for spec in specs2)

            self.assertEqual(rendered2.count("admin/css/widgets.css"), 1)
            self.assertEqual(rendered2.count("admin/jsi18n/"), 1)
            self.assertEqual(rendered2.count("function embedScript(url)"), 1)
            self.assertEqual(rendered2.count('<div class="admindatefilter">'), 2)
