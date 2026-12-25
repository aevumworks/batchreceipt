# Verify the intended QR payload in the delivered raster

A poster can have a readable QR code that points to the wrong campaign
or document. File presence or a transport checksum cannot decide whether
the decoded content matches the independently approved value.

After exporting your final **opaque, single-frame PNG or JPEG** (up to
20 million pixels), save the intended payload in a separate local byte
file. For a text payload use its exact encoding, for example:

```sh
python -c "from pathlib import Path; Path('expected.bin').write_bytes(b'DEMO-71')"
python -m pip install Pillow zxing-cpp==3.2.2
python examples/qr_payload_receipt.py final.png expected.bin
```

The script decodes ordinary QR symbols with ZXing-C++, using EXIF
orientation for JPEG, and compares the one successfully decoded symbol's
raw bytes to the expected file. No newline stripping, text normalization,
opening the encoded destination, network call or payload logging. It
reports only a status, count and match flag. It refuses transparent
images: composite using the actual intended background first.

| Exit | Meaning |
| --- | --- |
| 0 | Exactly one successfully decoded QR and byte-exact payload match |
| 1 | No decoded QR, multiple decoded QRs or a different payload |
| 2 | Invalid input, optional dependency unavailable or decoder error |

Observed with **python-qrcode 9.0rc3**, Inkscape and **ZXing-C++ 3.2.2**:
three locally generated 600×420 fictional poster tiles containing a
300px rendered SVG circle-module QR (four-module border), a different
valid QR, and a placeholder. The exact independent expected value passed,
the wrong readable value failed, and the placeholder returned no code.
Independent unit fixtures also distinguish two decoded QRs (including
two identical payloads), UTF-8 bytes and an intentional trailing newline,
and reject transparent exports. Five test methods passed.

To run the optional synthetic tests, with Pillow and ZXing installed:

```sh
python -m pip install qrcode==9.0rc3
python -m unittest examples.test_qr_payload_receipt -v
```

This is a local raster-specific **decoded content** check, not a QR
quality grade, phone/print scan certification, URL safety check, proof
that no additional unreadable symbols are present, or control over the
destination. Micro QR, rMQR and other barcode types are outside scope.
Keep expected and decoded content private; do not upload customer
posters merely to check the payload. The core BatchReceipt has no new
dependencies.
