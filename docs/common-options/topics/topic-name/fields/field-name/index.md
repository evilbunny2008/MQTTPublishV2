---
title: field-name
parent: Fields
nav_order: 1
---

## [[[[[field-name]]]]] sections

### ignore

Controls if the field should be ignore (not published).
Valid values are `true` or `false`.
Default value is `false`.

### name

The WeeWX name of the data to be published.
The default is the config section (field-name) value.

### unit

The WeeWX unit to convert the data being published to.
Default value is `None`.

### publish_none_value

Controls if data with a value of `None` should be published.
Valud values are `true` or `false`.
The default value is `false`.

### append_unit_label

Controls if the Weewx unit label should be appended to the data being published.
Valid values are `true` or `false`.
The default value is ``true`.

### conversion_type

The data type conversion to apply to the data being published.
Valid values are `string`, `integer`, `float` or `ordinal_compass`.
By default no conversion is done.

### format_string

The formatting to apply to the data being published.
Only used when `conversion_type` is `string`.
The default value is `%s`.

### round

The number of decimals to round the data to, after converting it to `unit`.
The default is the value of the topic.

### suppression_threshold

How much the value has to differ from the last one published to count as changed.
Only used when the topic has a `minimum_interval`.
The default is the value of the topic.
