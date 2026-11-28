import argparse, hashlib
from pathlib import Path
import boto3

def upload(bucket, root):
    s3=boto3.client("s3")
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not p.is_file(): continue
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        key=f"evidence/{digest}/{p.name}"
        s3.upload_file(str(p),bucket,key,ExtraArgs={"ServerSideEncryption":"AES256","Metadata":{"sha256":digest}})
        print(f"s3://{bucket}/{key}")
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("bucket")
    a.add_argument("directory",type=Path)
    args=a.parse_args()
    upload(args.bucket,args.directory)
