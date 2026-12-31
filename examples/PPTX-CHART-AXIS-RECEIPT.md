# Check unsigned chart axis IDs and direct reference identity

[python-pptx #1175](https://github.com/scanny/python-pptx/issues/1175)
reports negative axis IDs in generated chart XML. The chart schema
defines axis identifiers as unsigned integers; a reader may tolerate
negative values without making them valid declarations.

With installed python-pptx 1.0.2 and separately imported source
at [278b47b](https://github.com/scanny/python-pptx/tree/278b47b1dedd5b46ee84c286e77cdfb0bf4594be)
(the latter also reports version 1.0.2), we generated 29 supported
chart variants per runtime into actual PPTX packages. Each produced
19 charts with invalid negative axis IDs (105 invalid nodes), six
axis-bearing charts with valid IDs and four axisless charts.
The independent graph check found existing references intact.

For an experimental control, the negative integers were remapped
to their unsigned 32-bit equivalents **in a copy** of each synthetic
chart part. Both original declarations and references were rewritten
consistently. All 25 axis-bearing controls per runtime passed,
and the four axisless controls were explicitly not applicable.
The checker also independently agrees with a focused
`xs:unsignedInt` datatype validation of each inspected identifier.
This is not a full chart or package XSD validation, an automatic
repair of a customer's presentation, or a claim about PowerPoint
rendering.

## Inspect a pinned selected chart part

```sh
batchreceipt --verify-pptx-chart-axes presentation.pptx --part ppt/charts/chart1.xml --require-sha256 APPROVED_PPTX_SHA256
```

Use the exact independently approved PPTX bytes and selected chart
part. The dependency-free installed CLI, source script and portable
zipapp share one implementation. It checks the selected ordinary
plot's axis declarations and graph: unsigned 32-bit values, duplicate
axis IDs, unresolved cross and plot references, self-crossings,
repeated plot references and unused declarations. Axisless charts
are explicitly not applicable. It does not inspect all chart parts
or independently determine which chart is attached to a slide.
Output is counts and status, not sheet values or chart images.

Exit 0 matches the narrow policy; 1 differs; 2 invalid, unavailable
or not applicable. Inputs are read only. The script neither
updates chart IDs nor certifies Office or schema compatibility.

```sh
python -S -B -m unittest examples.test_pptx_chart_axis_receipt_native test_pptx_chart_axis_cli
python -m pip install python-pptx==1.0.2 lxml==6.1.1 Pillow==13.0.0 XlsxWriter==3.3.5
python -B -m examples.pptx_chart_axis_replay
```

[Recorded observations](pptx-chart-axis-observed.json) include all
29 generated variants. The native replay produces fresh synthetic
packages, checks both unsigned type and reference graph and
compares the read-only receipt to the independent graph observation.


## Verify the directly attached chart roster (development source)

```sh
batchreceipt --verify-pptx-chart-roster presentation.pptx --require-sha256 APPROVED_PPTX_SHA256
```

This version walks the presentation's actual slide order, resolves each direct chart relationship, checks all unique attached chart parts, and reports chartless, axisless, invalid, unused relationship and orphan-part cases separately. A strict roster rejects unattached ordinary chartSpace parts (not chart styles) and unused chart relationships; this is an explicit acceptance policy, not a claim that every orphan is invalid OOXML. Axisless charts (e.g. pie) are not axis errors. No attached or inventory chart is not applicable (exit 2). Missing or unsupported bindings cause exit 2. No external links are read and no part is changed. This narrow inspector covers standard direct chart bindings on slides, not masters/layouts, relationship graphs outside that scope, ChartEx, or full OOXML schemas.

In 27 actual python-pptx 1.0.2 presentations with three charts each (81 chart bindings over two slides), the binding order matched independently captured public shape/slide IDs in all cases. 27 line, 27 column and 27 pie charts respectively had valid, negative, and inapplicable axis declarations. Eight whole presentations passed; in five cases checking the first chart alone passed but the full roster rejected a later invalid chart. This verifies why selecting chart1.xml is not sufficient for package acceptance.

```sh
python -S -B -m unittest test_pptx_chart_roster_cli
python -B -m examples.pptx_chart_roster_replay
```

This command requires a current development source/install/zipapp, not the fixed beta.2 release.
