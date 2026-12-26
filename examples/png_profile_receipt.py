"""Compare a trusted RGB PNG's embedded ICC profile and explicit sRGB conversion."""
import argparse
from io import BytesIO
import json
from pathlib import Path

MAX_BYTES=32*1024*1024
MAX_PIXELS=1_000_000
MAX_PROFILE=1024*1024


def inspect(path):
    from PIL import Image,ImageCms
    if not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise ValueError('expected a trusted small PNG')
    with path.open('rb') as stream:
        header=stream.read(29)
        if len(header)!=29 or header[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or header[24:26]!=b'\x08\x02':
            raise ValueError('expected 8-bit truecolor PNG')
        stream.seek(0)
        with Image.open(stream) as image:
            if image.format!='PNG' or image.mode!='RGB' or image.width*image.height>MAX_PIXELS or getattr(image,'n_frames',1)!=1 or 'transparency' in image.info:
                raise ValueError('expected a single RGB PNG within the pixel budget')
            image.load()
            profile=image.info.get('icc_profile')
            raw=image.tobytes()
            if profile is None:
                return image.size,raw,None,None
            if not isinstance(profile,bytes) or not 0<len(profile)<=MAX_PROFILE:
                raise ValueError('embedded profile unavailable or outside budget')
            source=ImageCms.ImageCmsProfile(BytesIO(profile))
            target=ImageCms.createProfile('sRGB')
            converted=ImageCms.profileToProfile(image,source,target,renderingIntent=1,outputMode='RGB')
            return image.size,raw,profile,converted.tobytes()


def compare(approved,received):
    a,b=inspect(approved),inspect(received)
    if a[2] is None:raise ValueError('reference must contain a supported embedded ICC profile')
    same_size=a[0]==b[0]
    return {'scope':'embedded_icc_and_explicit_srgb_rgb8_conversion','dimensions_match':same_size,
            'raw_rgb_matches':same_size and a[1]==b[1],
            'profile_matches':a[2]==b[2], 'received_profile_present':b[2] is not None,
            'managed_rgb_matches':None if b[3] is None else same_size and a[3]==b[3],
            'managed_changed_pixels':None if b[3] is None or not same_size else sum(
                a[3][i:i+3]!=b[3][i:i+3] for i in range(0,len(a[3]),3))}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('received',type=Path)
    p.add_argument('--require',choices=('profile','managed-rgb'),required=True)
    args=p.parse_args(argv)
    try:
        from PIL import ImageCms,UnidentifiedImageError,Image
    except ImportError:p.exit(2,'optional Pillow/LittleCMS unavailable\n')
    try:result=compare(args.approved,args.received)
    except (OSError,ValueError,TypeError,ImageCms.PyCMSError,UnidentifiedImageError,Image.DecompressionBombError) as e:
        p.exit(2,f'review unavailable: {type(e).__name__}\n')
    matched=result['profile_matches'] if args.require=='profile' else result['managed_rgb_matches']
    print(json.dumps({**result,'required':args.require,'matched':matched},sort_keys=True))
    return 2 if matched is None else int(not matched)


if __name__=='__main__':raise SystemExit(main())
