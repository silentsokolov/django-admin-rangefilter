# -*- coding: utf-8 -*-

import datetime

import django

try:
    import pytz
except ImportError:
    pytz = None

from collections import OrderedDict

from django import forms
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.widgets import AdminDateWidget
from django.contrib.admin.widgets import AdminSplitDateTime as BaseAdminSplitDateTime
from django.db.models import Count, DateField, DateTimeField, Q
from django.template.defaultfilters import slugify
from django.templatetags.static import StaticNode
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.html import format_html

if django.VERSION >= (2, 0, 0):
    from django.utils.translation import gettext_lazy as _
else:
    from django.utils.translation import ugettext_lazy as _  # pylint: disable=E0611

USE_END_MICROSECOND = getattr(settings, "RANGEFILTERS_USE_FILTER_END_MICROSECOND", False)


class OnceCallMedia(object):
    _is_rendered = False

    def __str__(self):
        return str([str(s) for s in self._js])

    def __repr__(self):
        return "OnceCallMedia(js=%r)" % ([str(s) for s in self._js])

    def __call__(self):
        if self._is_rendered:
            return []

        self._is_rendered = True
        return self._js

    def get_js(self):
        return [
            StaticNode.handle_simple("admin/js/calendar.js"),
            StaticNode.handle_simple("admin/js/admin/DateTimeShortcuts.js"),
        ]

    _js = property(get_js)


class AdminSplitDateTime(BaseAdminSplitDateTime):
    def format_output(self, rendered_widgets):
        return format_html(
            '<p class="datetime">{}</p><p class="datetime rangetime">{}</p>',
            rendered_widgets[0],
            rendered_widgets[1],
        )


class BaseRangeFilter(admin.filters.FieldListFilter):  # pylint: disable=abstract-method
    _assets_request_key = "DJANGO_RANGEFILTER_ASSETS_RENDERED"

    def __init__(self, field, request, params, model, model_admin, field_path):
        self.lookup_kwarg_gte = "{0}__range__gte".format(field_path)
        self.lookup_kwarg_lte = "{0}__range__lte".format(field_path)

        super(BaseRangeFilter, self).__init__(
            field, request, params, model, model_admin, field_path
        )

        self.default_gte, self.default_lte = self._get_default_values(
            request, model_admin, field_path
        )
        self.title = self._get_default_title(request, model_admin, field_path)

        self.request = request
        self.model_admin = model_admin
        self._assets_rendered = False
        self.form = self.get_form(request)

    def _get_default_title(self, request, model_admin, field_path):
        if hasattr(self, "__from_builder"):
            return self.default_title or self.title

        title_method_name = "get_rangefilter_{0}_title".format(field_path)
        title_method = getattr(model_admin, title_method_name, None)

        if not callable(title_method):
            return self.title

        return title_method(request, field_path)

    def _get_default_values(self, request, model_admin, field_path):
        if hasattr(self, "__from_builder"):
            return self.default_start, self.default_end

        default_method_name = "get_rangefilter_{0}_default".format(field_path)
        default_method = getattr(model_admin, default_method_name, None)

        if not callable(default_method):
            return None, None

        return default_method(request)

    def get_form(self, _request):
        raise NotImplementedError()

    @property
    def should_render_assets(self):
        if self.request is not None:
            if getattr(self.request, self._assets_request_key, False):
                return False
            setattr(self.request, self._assets_request_key, True)
            return True
        if getattr(self, "_assets_rendered", False):
            return False
        self._assets_rendered = True
        return True


class DateRangeFilter(BaseRangeFilter):
    _request_key = "DJANGO_RANGEFILTER_ADMIN_JS_LIST"

    def choices(self, changelist):
        yield {
            # slugify converts any non-unicode characters to empty characters
            # but system_name is required, if title converts to empty string use id
            # https://github.com/silentsokolov/django-admin-rangefilter/issues/18
            "system_name": force_str(
                slugify(self.title) if slugify(self.title) else id(self.title)
            ),
            "query_string": changelist.get_query_string({}, remove=self.expected_parameters()),
        }

    def queryset(self, request, queryset):
        if self.form.is_valid():
            validated_data = dict(self.form.cleaned_data.items())
            if validated_data:
                return queryset.filter(**self._make_query_filter(request, validated_data))
        return queryset

    def expected_parameters(self):
        return [self.lookup_kwarg_gte, self.lookup_kwarg_lte]

    def get_facet_counts(self, pk_attname, filtered_qs):
        return {}

    def get_template(self):
        if django.VERSION[:2] <= (1, 8):
            return "rangefilter/date_filter_1_8.html"

        if django.VERSION[:2] <= (4, 0):
            return "rangefilter/date_filter_4_0.html"

        return "rangefilter/date_filter.html"

    template = property(get_template)

    def get_form(self, _request):
        form_class = self._get_form_class()

        if django.VERSION[:2] >= (5, 0):
            for name, value in self.used_parameters.items():
                if isinstance(value, list):
                    self.used_parameters[name] = value[-1]

        return form_class(self.used_parameters or None)

    def get_timezone(self, _request):
        return timezone.get_current_timezone()

    @staticmethod
    def make_dt_aware(value, tzname):
        if settings.USE_TZ:
            if django.VERSION <= (4, 0, 0) and pytz is not None:
                default_tz = tzname
                if value.tzinfo is not None:
                    value = default_tz.normalize(value)
                else:
                    value = default_tz.localize(value)
            else:
                value = value.replace(tzinfo=tzname)
        return value

    def _make_query_filter(self, request, validated_data):
        query_params = {}
        date_value_gte = validated_data.get(self.lookup_kwarg_gte, None)
        date_value_lte = validated_data.get(self.lookup_kwarg_lte, None)

        if date_value_gte:
            query_params["{0}__gte".format(self.field_path)] = self._make_bound(
                request, date_value_gte, datetime.time.min
            )
        if date_value_lte:
            query_params["{0}__lte".format(self.field_path)] = self._make_bound(
                request, date_value_lte, datetime.time.max
            )

        return query_params

    def _make_bound(self, request, date_value, bound_time):
        # A DateField turns an aware datetime into a date in the default time zone,
        # which shifts the bound by a day whenever the current time zone differs (#130).
        # Dates compare correctly as they are.
        if isinstance(self.field, DateField) and not isinstance(self.field, DateTimeField):
            return date_value

        return self.make_dt_aware(
            datetime.datetime.combine(date_value, bound_time),
            self.get_timezone(request),
        )

    def _get_form_fields(self):
        return OrderedDict(
            (
                (
                    self.lookup_kwarg_gte,
                    forms.DateField(
                        label="",
                        widget=AdminDateWidget(attrs={"placeholder": _("From date")}),
                        localize=True,
                        required=False,
                        initial=self.default_gte,
                    ),
                ),
                (
                    self.lookup_kwarg_lte,
                    forms.DateField(
                        label="",
                        widget=AdminDateWidget(attrs={"placeholder": _("To date")}),
                        localize=True,
                        required=False,
                        initial=self.default_lte,
                    ),
                ),
            )
        )

    def _get_form_class(self):
        fields = self._get_form_fields()

        form_class = type(str("DateRangeForm"), (forms.BaseForm,), {"base_fields": fields})

        # lines below ensure that the js static files are loaded just once
        # even if there is more than one DateRangeFilter in use
        js_list = getattr(self.request, self._request_key, None)
        if not js_list:
            js_list = OnceCallMedia()
            setattr(self.request, self._request_key, js_list)

        form_class.js = js_list

        return form_class


class DateTimeRangeFilter(DateRangeFilter):
    def expected_parameters(self):
        expected_fields = []
        for field in [self.lookup_kwarg_gte, self.lookup_kwarg_lte]:
            for i in range(2):
                expected_fields.append("{}_{}".format(field, i))

        return expected_fields

    def _get_form_fields(self):
        return OrderedDict(
            (
                (
                    self.lookup_kwarg_gte,
                    forms.SplitDateTimeField(
                        label="",
                        widget=AdminSplitDateTime(attrs={"placeholder": _("From date")}),
                        localize=True,
                        required=False,
                        initial=self.default_gte,
                    ),
                ),
                (
                    self.lookup_kwarg_lte,
                    forms.SplitDateTimeField(
                        label="",
                        widget=AdminSplitDateTime(attrs={"placeholder": _("To date")}),
                        localize=True,
                        required=False,
                        initial=self.default_lte,
                    ),
                ),
            )
        )

    def _make_query_filter(self, request, validated_data):
        query_params = {}
        date_value_gte = validated_data.get(self.lookup_kwarg_gte, None)
        date_value_lte = validated_data.get(self.lookup_kwarg_lte, None)

        if date_value_gte:
            query_params["{0}__gte".format(self.field_path)] = self.make_dt_aware(
                date_value_gte, self.get_timezone(request)
            )
        if date_value_lte:
            end_dt = self.make_dt_aware(date_value_lte, self.get_timezone(request))
            if USE_END_MICROSECOND:
                end_dt = end_dt.replace(microsecond=999999)

            query_params["{0}__lte".format(self.field_path)] = end_dt

        return query_params


class NumericRangeFilter(BaseRangeFilter):
    def choices(self, changelist):
        yield {
            "system_name": force_str(
                slugify(self.title) if slugify(self.title) else id(self.title)
            ),
            "query_string": changelist.get_query_string({}, remove=self.expected_parameters()),
        }

    def queryset(self, request, queryset):
        if self.form.is_valid():
            validated_data = dict(self.form.cleaned_data.items())
            if validated_data:
                return queryset.filter(**self._make_query_filter(request, validated_data))
        return queryset

    def expected_parameters(self):
        return [self.lookup_kwarg_gte, self.lookup_kwarg_lte]

    def get_facet_counts(self, pk_attname, filtered_qs):
        return {}

    def get_template(self):
        if django.VERSION[:2] <= (4, 0):
            return "rangefilter/numeric_filter_4_0.html"

        return "rangefilter/numeric_filter.html"

    template = property(get_template)

    def get_form(self, _request):
        form_class = self._get_form_class()

        if django.VERSION[:2] >= (5, 0):
            for name, value in self.used_parameters.items():
                if isinstance(value, list):
                    self.used_parameters[name] = value[-1]

        return form_class(self.used_parameters or None)

    def _get_form_fields(self):
        return OrderedDict(
            (
                (
                    self.lookup_kwarg_gte,
                    forms.FloatField(
                        label="",
                        widget=forms.NumberInput(attrs={"placeholder": _("From")}),
                        required=False,
                        localize=True,
                        initial=self.default_gte,
                    ),
                ),
                (
                    self.lookup_kwarg_lte,
                    forms.FloatField(
                        label="",
                        widget=forms.NumberInput(attrs={"placeholder": _("To")}),
                        localize=True,
                        required=False,
                        initial=self.default_lte,
                    ),
                ),
            )
        )

    def _get_form_class(self):
        fields = self._get_form_fields()

        form_class = type(str("NumericRangeFilter"), (forms.BaseForm,), {"base_fields": fields})

        return form_class

    def _make_query_filter(self, _request, validated_data):
        query_params = {}
        value_gte = validated_data.get(self.lookup_kwarg_gte, None)
        value_lte = validated_data.get(self.lookup_kwarg_lte, None)

        if value_gte is not None:
            query_params["{0}__gte".format(self.field_path)] = value_gte
        if value_lte is not None:
            query_params["{0}__lte".format(self.field_path)] = value_lte

        return query_params


class BaseRangeQuickSelectListFilter(admin.DateFieldListFilter):
    def get_template(self):
        return "rangefilter/date_range_quick_select_list_filter.html"

    template = property(get_template)

    def choices(self, changelist):
        yield {
            "system_name": force_str(
                slugify(self.title) if slugify(self.title) else id(self.title)
            ),
            "query_string": changelist.get_query_string({}, remove=self.expected_parameters()),
        }
        yield from admin.DateFieldListFilter.choices(self, changelist)

    def get_facet_counts(self, pk_attname, filtered_qs):
        # The quick-select links use UI parameter keys (e.g. ``field__range__gte``)
        # that are not valid ORM lookups, so - unlike DateFieldListFilter - they
        # cannot be fed straight into ``Q(**param_dict)``. Route each link through
        # the filter form and ``_make_query_filter``, the same translation used by
        # ``queryset()``, before aggregating facet counts.
        form_class = self._get_form_class()
        counts = {}
        for i, (_, param_dict) in enumerate(self.links):
            query_filter = {}
            if param_dict:
                form = form_class(param_dict)
                if form.is_valid():
                    query_filter = self._make_query_filter(self.request, dict(form.cleaned_data))
            counts["{0}__c".format(i)] = Count(pk_attname, filter=Q(**query_filter))
        return counts

    def _make_query_filter(self, request, validated_data):
        query_params = super()._make_query_filter(request, validated_data)
        date_value_gte = validated_data.get(self.lookup_kwarg_gte, None)
        date_value_lte = validated_data.get(self.lookup_kwarg_lte, None)
        if self.field.null:
            date_value_isnull = validated_data.get(self.lookup_kwarg_isnull, None)

            if date_value_isnull is not None and not any([date_value_lte, date_value_gte]):
                query_params[self.lookup_kwarg_isnull] = date_value_isnull

        return query_params

    def _get_form_fields(self):
        fields = super()._get_form_fields()
        if self.field.null:
            fields.update(
                OrderedDict(
                    (
                        (
                            self.lookup_kwarg_isnull,
                            forms.BooleanField(
                                label="",
                                localize=True,
                                required=False,
                                widget=forms.HiddenInput,
                            ),
                        ),
                    )
                )
            )
        return fields


class DateRangeQuickSelectListFilter(BaseRangeQuickSelectListFilter, DateRangeFilter):
    def __init__(self, field, request, params, model, model_admin, field_path):
        super().__init__(field, request, params, model, model_admin, field_path)

        now = timezone.now()
        if timezone.is_aware(now):
            now = timezone.localtime(now)

        today = now
        if today.month == 12:
            next_month = today.replace(year=today.year + 1, month=1, day=1)
            next_month = next_month - datetime.timedelta(days=1)
        else:
            next_month = today.replace(month=today.month + 1, day=1)
            next_month = next_month - datetime.timedelta(days=1)
        next_year = today.replace(year=today.year + 1, month=1, day=1)
        next_year = next_year - datetime.timedelta(days=1)

        self.links = (
            (_("Any date"), {}),
            (
                _("Today"),
                {
                    self.lookup_kwarg_gte: today.date(),
                    self.lookup_kwarg_lte: today.date(),
                },
            ),
            (
                _("Past 7 days"),
                {
                    self.lookup_kwarg_gte: (today - datetime.timedelta(days=7)).date(),
                    self.lookup_kwarg_lte: today.date(),
                },
            ),
            (
                _("This month"),
                {
                    self.lookup_kwarg_gte: today.replace(day=1).date(),
                    self.lookup_kwarg_lte: next_month.date(),
                },
            ),
            (
                _("This year"),
                {
                    self.lookup_kwarg_gte: today.replace(month=1, day=1).date(),
                    self.lookup_kwarg_lte: next_year.date(),
                },
            ),
        )
        if field.null:
            self.lookup_kwarg_isnull = "%s__isnull" % field_path
            self.links += (
                (_("No date"), {self.field_generic + "isnull": True}),
                (_("Has date"), {self.field_generic + "isnull": False}),
            )

    def expected_parameters(self):
        params = [self.lookup_kwarg_gte, self.lookup_kwarg_lte]
        if self.field.null:
            params.append(self.lookup_kwarg_isnull)
        return params


class DateTimeRangeQuickSelectListFilter(BaseRangeQuickSelectListFilter, DateTimeRangeFilter):
    def __init__(self, field, request, params, model, model_admin, field_path):
        super().__init__(field, request, params, model, model_admin, field_path)
        self.lookup_kwarg_gte_time = "{0}__range__gte_1".format(field_path)
        self.lookup_kwarg_lte_time = "{0}__range__lte_1".format(field_path)

        now = timezone.now()
        if timezone.is_aware(now):
            now = timezone.localtime(now)

        today = now
        if today.month == 12:
            next_month = today.replace(year=today.year + 1, month=1, day=1)
            next_month = next_month - datetime.timedelta(days=1)
        else:
            next_month = today.replace(month=today.month + 1, day=1)
            next_month = next_month - datetime.timedelta(days=1)
        next_year = today.replace(year=today.year + 1, month=1, day=1)
        next_year = next_year - datetime.timedelta(days=1)

        self.links = (
            (_("Any date"), {}),
            (
                _("Today"),
                {
                    self.lookup_kwarg_gte + "_0": today.date(),
                    self.lookup_kwarg_gte_time: "00:00:00",
                    self.lookup_kwarg_lte + "_0": today.date(),
                    self.lookup_kwarg_lte_time: "23:59:59.999999",
                },
            ),
            (
                _("Past 7 days"),
                {
                    self.lookup_kwarg_gte + "_0": (today - datetime.timedelta(days=7)).date(),
                    self.lookup_kwarg_gte_time: "00:00:00",
                    self.lookup_kwarg_lte + "_0": today.date(),
                    self.lookup_kwarg_lte_time: "23:59:59.999999",
                },
            ),
            (
                _("This month"),
                {
                    self.lookup_kwarg_gte + "_0": today.replace(day=1).date(),
                    self.lookup_kwarg_gte_time: "00:00:00",
                    self.lookup_kwarg_lte + "_0": next_month.date(),
                    self.lookup_kwarg_lte_time: "23:59:59.999999",
                },
            ),
            (
                _("This year"),
                {
                    self.lookup_kwarg_gte + "_0": today.replace(month=1, day=1).date(),
                    self.lookup_kwarg_gte_time: "00:00:00",
                    self.lookup_kwarg_lte + "_0": next_year.date(),
                    self.lookup_kwarg_lte_time: "23:59:59.999999",
                },
            ),
        )
        if field.null:
            self.lookup_kwarg_isnull = "%s__isnull" % field_path
            self.links += (
                (_("No date"), {self.field_generic + "isnull": True}),
                (_("Has date"), {self.field_generic + "isnull": False}),
            )

    def expected_parameters(self):
        expected_fields = []
        for field in [self.lookup_kwarg_gte, self.lookup_kwarg_lte]:
            for i in range(2):
                expected_fields.append("{}_{}".format(field, i))

        if self.field.null:
            expected_fields.append(self.lookup_kwarg_isnull)

        return expected_fields


def _create_filter_builder(filter_class, class_name):
    def builder(title=None, default_start=None, default_end=None):
        return type(
            str(class_name),
            (filter_class,),
            {
                "__from_builder": True,
                "default_title": title,
                "default_start": default_start,
                "default_end": default_end,
            },
        )

    return builder


DateRangeFilterBuilder = _create_filter_builder(DateRangeFilter, "DateRangeFilter")
DateTimeRangeFilterBuilder = _create_filter_builder(DateTimeRangeFilter, "DateTimeRangeFilter")
NumericRangeFilterBuilder = _create_filter_builder(NumericRangeFilter, "NumericRangeFilter")
DateRangeQuickSelectListFilterBuilder = _create_filter_builder(
    DateRangeQuickSelectListFilter, "DateRangeQuickSelectListFilter"
)
DateTimeRangeQuickSelectListFilterBuilder = _create_filter_builder(
    DateTimeRangeQuickSelectListFilter, "DateTimeRangeQuickSelectListFilter"
)
