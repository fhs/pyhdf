#!/usr/bin/env python

import os
import shutil
import tempfile
import pyhdf.V  # HDF.vgstart() needs it
from pyhdf.HDF import HDF, HC

def test_vgroup_name_and_class():
    vg_name = 'group-' + 'n'*200
    vg_class = 'class-' + 'c'*200

    temp = tempfile.mkdtemp(prefix='pyhdf_')
    try:
        path = os.path.join(temp, "test.hdf")

        # create a file with one named and classed vgroup
        hdf = HDF(path, HC.WRITE|HC.CREATE)
        v = hdf.vgstart()
        vg = v.create(vg_name)
        vg._class = vg_class
        vg.detach()
        v.end()
        hdf.close()

        # check we can read the name and class back
        hdf = HDF(path)
        v = hdf.vgstart()
        vg = v.attach(v.find(vg_name))
        name, cls = vg._name, vg._class
        vg.detach()
        v.end()
        hdf.close()
        assert name == vg_name
        assert cls == vg_class
    finally:
        shutil.rmtree(temp)
