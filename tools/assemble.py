#!/usr/bin/env python3
"""Fills the logo path and build stamp into index.html (run after editing index.src.html)."""
import datetime, os, re
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w, d = open(os.path.join(root, 'tools', 'wordmark.txt')).read().split('\n', 1)
src = open(os.path.join(root, 'index.src.html')).read()
out = src.replace('WM_PATH', d.strip()).replace('WM_W', w.strip()).replace('BUILD_ID', datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S'))
open(os.path.join(root, 'index.html'), 'w').write(out)
print('index.html', len(out))
