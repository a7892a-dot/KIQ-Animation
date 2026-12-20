"""Fetch pinned free source packages/weights; never copy model weights into Git."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from sdcpp_trials import BASE, LAB, MODELS, SD


def hash_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def dynamic_download(url,path,expected_size,expected_hash=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        interim=path.with_suffix(path.suffix+'.part')
        subprocess.run(['curl','--disable','--fail','--silent','--show-error','--location',
                        '--continue-at','-','--max-time','930','-o',str(interim),url],check=True)
        assert interim.stat().st_size==expected_size, path
        if expected_hash is not None:
            assert hash_file(interim)==expected_hash,path
        os.replace(interim,path)
    assert path.stat().st_size==expected_size,path
    if expected_hash is not None:
        assert hash_file(path)==expected_hash,path


def main():
    pins=json.loads((BASE/'evidence/model-lock.json').read_text())
    for filename,record in pins['models'].items():
        dynamic_download(record['url'],MODELS/filename,record['size'],record['sha256'])
    binary=pins['sd_cpp_release']
    dest=LAB/'tools'/binary['filename']
    dest.parent.mkdir(parents=True,exist_ok=True)
    dynamic_download(binary['url'],dest,binary['size'],binary['sha256'])
    subprocess.run(['unzip','-nq',dest,'-d',LAB/'tools/sd-cpu-release'],check=True)
    if not SD.exists():
        subprocess.run(['git','clone','--depth','1','--branch',binary['tag'],
                        'https://github.com/leejet/stable-diffusion.cpp.git',SD],check=True)
    assert subprocess.check_output(['git','-C',SD,'rev-parse','HEAD'],text=True).strip()==binary['commit']


if __name__=='__main__':
    main()
