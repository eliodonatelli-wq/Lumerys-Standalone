"""Experimental, file-based frontend; shared RC12 engine remains unmodified."""
import argparse, sys
from pathlib import Path
from types import SimpleNamespace
import hashlib, logging
from copy import deepcopy
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'runtime'))
if (ROOT/'_lumerys_rc12_lib.zip').is_file():
    sys.path.insert(0,str(ROOT/'_lumerys_rc12_lib.zip'))
import numpy as np
from astropy.io import fits
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QAction,QKeySequence
from PyQt6.QtWidgets import QApplication,QFileDialog,QMessageBox,QHBoxLayout,QLabel,QPushButton
from lumerys_rc12.lumerys_core import __version__
from lumerys_rc12.lumerys_core import ui,node_canvas
from lumerys_rc12.lumerys_core.vendor.ghs.core import prepare
# Hide the external SyQon module from this independent prototype's add menus.
catalog=node_canvas.MODULE_CATALOG
node_canvas.MODULE_CATALOG=ui.MODULE_CATALOG=catalog

def read_fits(path):
    path=Path(path).resolve()
    with fits.open(path,memmap=False) as hdus:
        h=next((x for x in hdus if x.is_image and x.data is not None),None)
        if h is None:raise ValueError('No image in FITS file.')
        a=np.asarray(h.data)
        if a.ndim==3 and a.shape[0] in (1,3):a=np.moveaxis(a,0,-1)
        if a.ndim==3 and a.shape[-1]==1:a=a[...,0]
        if a.ndim not in (2,3) or (a.ndim==3 and a.shape[-1]!=3):raise ValueError('Open a mono or RGB FITS image.')
        a=prepare(a)
        if not np.isfinite(a).all():raise ValueError('The FITS contains non-finite pixels.')
        a.setflags(write=False)
        return a,{'_fits_header':h.header.copy(),'source_file':str(path)}

class IndependentHost:
    name='Lumerys Standalone'
    def __init__(self,path,image,meta):
        self.settings=QSettings('Lumerys','StandaloneLab')
        self.docs={}
        self.add_document(path,image,meta)
    def add_document(self,path,image,meta):
        uid=hashlib.sha256(image.tobytes()).hexdigest()
        doc=SimpleNamespace(uid=uid,image=image,metadata=deepcopy(meta),title=Path(path).name)
        self.docs[uid]=(doc.title,doc)
    def documents(self):return dict(self.docs)
    def log(self,message):logging.getLogger('lumerys').error('%s',message)
    def choose_starnet(self,parent=None):
        value=self.settings.value('starnet_executable','',type=str)
        file,_=QFileDialog.getOpenFileName(parent,'Choose StarNet 2.1 executable',value)
        if file:
            p=Path(file)
            if not p.is_file() or not (p.parent/'StarNet2_weights.pt').is_file():
                raise ValueError('Choose the executable with StarNet2_weights.pt beside it.')
            self.settings.setValue('starnet_executable',str(p))
        return file
    def starnet_paths(self):
        path=self.settings.value('starnet_executable','',type=str)
        if not path:path=self.choose_starnet()
        p=Path(path)
        if not path or not p.is_file() or not (p.parent/'StarNet2_weights.pt').is_file():
            raise ValueError('Configure StarNet 2.1 in Preferences first.')
        return p,p.parent/'StarNet2_weights.pt'

class LabWindow(ui.ChainDialog):
    def __init__(self,path,controller):
        self.source_path=Path(path)
        source,meta=read_fits(path)
        super().__init__(source,meta,IndependentHost(path,source,meta))
        self.controller=controller
        self.setWindowTitle('LUMERYS Standalone Lab · '+self.source_path.name)
        self.render_button.hide()
        self.path.setText(str(self.source_path.with_name(self.source_path.stem+'_lumerys.fits')))
        row=QHBoxLayout()
        def add(text,fn):
            b=QPushButton(text);b.clicked.connect(fn);row.addWidget(b);return b
        self.open_file_btn=add('Open FITS…',self.open_new)
        add('Add reference FITS…',self.add_reference)
        add('Export FITS…',self.export_direct)
        add('Preferences…',self.preferences)
        note=QLabel('Star separation / SyQon: Coming Soon');note.setStyleSheet('color:#91a4bf;font-size:10px')
        row.addWidget(note);row.addStretch()
        self.layout().insertLayout(1,row)
        action=QAction('Open FITS',self);action.setShortcut(QKeySequence.StandardKey.Open);action.triggered.connect(self.open_new);self.addAction(action)
    def open_new(self):
        if self.busy:
            QMessageBox.information(self,'Lumerys','Wait for the current calculation.');return
        file,_=QFileDialog.getOpenFileName(self,'Open FITS',str(self.source_path.parent),'FITS (*.fits *.fit *.fts);;All files (*)')
        if not file:return
        if self.editors and QMessageBox.question(self,'Open a different FITS?','The current chain will be closed. Save the project first if you need it.')!=QMessageBox.StandardButton.Yes:return
        self.controller.open(file)
    def add_reference(self):
        file,_=QFileDialog.getOpenFileName(self,'Add reference FITS',str(self.source_path.parent),'FITS (*.fits *.fit *.fts)')
        if not file:return
        try:
            a,m=read_fits(file);self.host.add_document(file,a,m)
            QMessageBox.information(self,'Reference FITS',Path(file).name+' is available as a reference document.')
        except Exception as e:QMessageBox.warning(self,'Reference FITS',str(e))
    def export_direct(self):
        path,_=QFileDialog.getSaveFileName(self,'Export FITS (no overwrite)',self.path.text(),'FITS (*.fits)')
        if path:
            self.path.setText(path)
            self.export_fits()
    def preferences(self):
        msg=QMessageBox(self);msg.setWindowTitle('Preferences');msg.setText('External tools')
        msg.setInformativeText('StarNet configuration is reserved for a future integration. Separate Stars and SyQon are Coming Soon; AI denoise and deconvolution are not built into this prototype.')
        choose=msg.addButton('Locate StarNet…',QMessageBox.ButtonRole.ActionRole)
        msg.addButton(QMessageBox.StandardButton.Close);msg.exec()
        if msg.clickedButton()==choose:
            try:self.host.choose_starnet(self)
            except Exception as e:QMessageBox.warning(self,'StarNet',str(e))

class Controller:
    def __init__(self):self.current=None
    def open(self,path):
        try:new=LabWindow(path,self)
        except Exception as e:QMessageBox.critical(self.current,'Unable to open FITS',str(e));return False
        old=self.current;self.current=new;new.show()
        if old is not None:old.close()
        return True

def self_test(report):
    """Test the actual packaged program on a synthetic FITS, without a host."""
    import tempfile,time
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMenu
    from unittest.mock import patch
    folder=Path(tempfile.mkdtemp(prefix='lumerys-selftest-'))
    y,x=np.mgrid[:128,:160].astype('float32')
    mono=.3+.05*np.exp(-((x-47)/3)**2)-.08*np.exp(-((x-100)/6)**2)
    rgb=np.stack((mono,.8*mono,.55*mono),axis=-1).astype('float32')
    fits.PrimaryHDU(np.moveaxis(rgb,2,0),header=fits.Header({'CRPIX1':42.})).writeto(folder/'input.fits')
    app=QApplication.instance() or QApplication(['Lumerys self test'])
    w=LabWindow(folder/'input.fits',Controller());w.show();w.state.setCurrentIndex(2)
    seen={}
    def capture(menu,*args):
        seen.update({a.text():a.isEnabled() for a in menu.actions()})
    with patch.object(QMenu,'exec',new=capture):w.add_menu()
    assert not seen['Separate Stars… · Coming Soon'] and not seen['SyQon · Coming Soon']
    node=w.canvas.add_module('filament_wavelet')
    w.editors[node.key].spins['fine'].setValue(60);w.editors[node.key].spins['medium'].setValue(30)
    def wait():
        t=time.monotonic()+40
        while w.busy or w.pending or w.timer.isActive():
            assert time.monotonic()<t,w.status.text()
            app.processEvents();QTest.qWait(8)
    wait()
    assert w.displayed and not w.displayed.get('processing_error'),w.status.text()
    outpath=folder/'out.fits';w.path.setText(str(outpath));w.export_fits();wait()
    with fits.open(outpath,checksum=True) as hdus:
        out=np.moveaxis(hdus[0].data,0,2)
        assert out.shape==rgb.shape and np.isfinite(out).all() and not np.array_equal(out,rgb)
        assert hdus[0].header['CRPIX1']==42.
    assert 'sirilpy' not in sys.modules
    w.timer.stop();w.close()
    Path(report).write_text('PASS: independent FITS open, wavelets, native 32-bit FITS export, header, disabled modules.\n')
    return 0

def main():
    parser=argparse.ArgumentParser();parser.add_argument('image',nargs='?');parser.add_argument('--self-test')
    args=parser.parse_args()
    if args.self_test:
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        return self_test(args.self_test)
    app=QApplication.instance() or QApplication(['Lumerys Standalone Lab'])
    app.setApplicationName('LUMERYS Standalone Lab')
    c=Controller();path=args.image
    if not path:path,_=QFileDialog.getOpenFileName(None,'Open FITS','','FITS (*.fits *.fit *.fts);;All files (*)')
    if not path:return 0
    if not c.open(path):return 1
    return app.exec()

if __name__=='__main__':sys.exit(main())
