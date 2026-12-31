from pathlib import Path
import json
def run():
    report={}
    try:
        from ..src import timeline_core as c
        from types import SimpleNamespace as N
        from PySide6.QtWidgets import QApplication,QWidget
        from PySide6.QtGui import QImage,QPainter
        from PySide6.QtCore import Qt
        from ddm import plugins as api
        import importlib.util,sys
        spec=importlib.util.spec_from_file_location('ddm_plugin_local_audio_validation',Path(__file__).resolve().parents[1]/'plugin.py')
        m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
        assert isinstance(m.plugin,api.Plugin)
        records={}
        for i in range(32):assert c.put(records,{'room':str(i)})
        assert not c.put(records,{'room':'32'}) and c.put(records,{'room':'1'})
        assert c.local_audio_path('https://example.com/a.mp3') is None
        assert c.local_audio_path('file:///C:/audio.wav') is None
        assert c.local_audio_path('relative.wav') is None
        assert c.local_audio_path(r'\\server\share\a.mp3') is None
        rec={'room':'101','start':100.,'end':180.,'name':'Fixture','path':'fixture-not-audio'}
        snap=N(clips=[N(captured_until=200.,duration=40.),N(captured_until=240.,duration=20.)],offsets=[0.,40.])
        parts=c.segments(rec,snap)
        assert [(x['kind'],x['start'],x['end']) for x in parts]==[('audio',100.,160.),('video',160.,200.),('video',220.,240.)]
        assert c.target(parts,110)==('audio',10.,160.) and c.target(parts,170)==('video',10.,200.)
        assert c.target(parts,210) is None and c.target(parts,230)==('video',50.,240.)
        live=c.combine(None,snap,[dict(start=120.,end=230.,kind='audio',offset=0.,chunks=[])])
        assert c.target(live,201)==('audio',81.,220.)
        assert c.anchor(live,169)==139 and c.anchor(parts,221)==220
        assert c.anchor(parts,205) is None

        app=QApplication.instance() or QApplication([])
        class Host(QWidget):
            def __init__(self):
                super().__init__();self.tile=N(room={'room_id':'101'});self.calls=[]
                self.wall_replay=N(sources={'101':object()},_reviews={},_timeline=lambda rid:snap,toggle_review=self.toggle)
            def _tile_of(self,rid):return self.tile if rid=='101' else None
            def toggle(self,tile):
                self.wall_replay._reviews['101']=N(snapshot=snap,seek=lambda t:self.calls.append(t),go_latest=lambda:None)
        class Context:
            def __init__(self):self.window=Host();self.settings={}
            def register_workspace_control(self,*a,**k):return True
            def unregister_workspace_control(self,*a):pass
            def setting(self,k,d=None):return self.settings.get(k,d)
            def set_setting(self,k,v):self.settings[k]=v
        owner=m.Plugin();ctx=Context();owner.on_load(ctx);owner.attach();owner.records={'101':rec}
        assert owner.limit==32 and len(owner.parts('101'))==3
        assert not owner.ready() and not owner.candidates()
        ctx.window._ddm_offwall_v1=lambda:[]
        ctx.window._ddm_offwall_v1.audio_controls=True
        ctx.window.settings={'recording_replay_minutes':5}
        owner.set_channels(8)
        assert owner.limit==8 and owner.ready()
        assert owner.monitor_stats()[2]==300
        owner.set_channels(0)
        assert not owner.enabled and ctx.settings['last_channels']==8
        owner.pool.ring.add('42',100.,1.,b'local')
        assert owner.pool.ring.spans('42',310.)
        owner.pool.ring.window=180
        assert not owner.pool.ring.spans('42',310.)
        assert owner.seek_video('101',170) and ctx.window.calls==[10]
        assert not owner.seek_video('101',210)
        rates=[]
        track=N(player=N(setPlaybackRate=rates.append),rate=None,view=N(_speed=1.5))
        m.native.Track.sync_speed(track)
        m.native.Track.sync_speed(track)
        track.view._speed=.75
        m.native.Track.sync_speed(track)
        assert rates==[1.5,.75]
        owner.on_unload();app.processEvents()
        report=dict(result='PASS',capacity=32,combined_anchor=True,native_seek_fixture=True)
    except Exception as exc:
        import traceback
        report={'result':'FAIL','error':str(exc),'trace':traceback.format_exc()}
    Path(__file__).with_name('selfcheck_result.json').write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding='utf-8')
    return 0 if report.get('result')=='PASS' else 1
