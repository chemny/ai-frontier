"""Portable probes and owned-process checks; no media generation or live services."""
import ctypes, importlib.util, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S/'assets/workbench'))
import export_jobs as jobs
spec=importlib.util.spec_from_file_location('doctor_safety',S/'scripts/doctor.py');doctor=importlib.util.module_from_spec(spec);spec.loader.exec_module(doctor)

class MediaProbe(unittest.TestCase):
 def probe(self, result=None, error=None):
  with patch.object(doctor.shutil,'which',return_value='/configured/ffmpeg'),patch.object(doctor.subprocess,'run',return_value=result,side_effect=error) as run:
   value=doctor.probe_media_command('ffmpeg');self.assertEqual(run.call_args.args[0],['/configured/ffmpeg','-version']);self.assertEqual(run.call_args.kwargs['timeout'],5);return value
 def test_missing(self):
  with patch.object(doctor.shutil,'which',return_value=None),patch.object(doctor.subprocess,'run') as run:
   self.assertEqual(doctor.probe_media_command('ffmpeg')['reason'],'not_found');run.assert_not_called()
 def test_version(self):
  r=self.probe(subprocess.CompletedProcess([],0,'ffmpeg version 7.1 Copyright',''));self.assertEqual(r['status'],'ok');self.assertEqual(r['version'],'7.1')
 def test_git_build_on_stderr(self):
  r=self.probe(subprocess.CompletedProcess([],0,'','ffmpeg version N-12345-build'));self.assertEqual(r['status'],'ok')
 def test_nonzero(self):self.assertEqual(self.probe(subprocess.CompletedProcess([],127,'','failure'))['reason'],'nonzero_exit')
 def test_timeout(self):self.assertEqual(self.probe(error=subprocess.TimeoutExpired('ffmpeg',5))['reason'],'timeout')
 def test_not_executable(self):self.assertEqual(self.probe(error=PermissionError('denied'))['reason'],'not_executable')
 def test_wrong_program(self):self.assertEqual(self.probe(subprocess.CompletedProcess([],0,'not ffmpeg',''))['reason'],'unrecognized_version_output')
 def test_ffprobe_name_must_match(self):
  with patch.object(doctor.shutil,'which',return_value='/configured/ffprobe'),patch.object(doctor.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'ffmpeg version 7.1','')):
   self.assertEqual(doctor.probe_media_command('ffprobe')['status'],'missing')
 def test_failure_blocks_stage(self):
  with patch.object(doctor,'probe_media_command',return_value={'name':'ffmpeg','status':'missing','reason':'nonzero_exit','action':'repair'}):self.assertEqual(doctor.check({},'asr')['status'],'blocked')

class ProcessProbe(unittest.TestCase):
 def test_invalid_pid_never_signals(self):
  with patch.object(jobs.os,'kill',side_effect=AssertionError('must not signal')):
   for pid in [None,0,-1,True,'123',2**32]:self.assertIsNone(jobs.alive(pid))
 def test_posix_access_denied_unknown(self):
  with patch.object(jobs.sys,'platform','darwin'),patch.object(jobs.os,'kill',side_effect=PermissionError):self.assertIsNone(jobs.alive(123))
 def test_posix_exited(self):
  with patch.object(jobs.sys,'platform','darwin'),patch.object(jobs.os,'kill',side_effect=ProcessLookupError):self.assertIs(jobs.alive(123),False)
 def test_windows_dispatch_never_signals(self):
  with patch.object(jobs.sys,'platform','win32'),patch.object(jobs,'_windows_alive',return_value=True),patch.object(jobs.os,'kill',side_effect=AssertionError('must not signal')):self.assertIs(jobs.alive(123),True)
 def kernel(self,state=258,handle=123,error=0):
  k=MagicMock();k.OpenProcess.return_value=handle;k.WaitForSingleObject.return_value=state
  with patch.object(ctypes,'WinDLL',return_value=k,create=True),patch.object(ctypes,'get_last_error',return_value=error,create=True):value=jobs._windows_alive(789)
  k.OpenProcess.assert_called_once_with(0x00100000,False,789)
  if handle:k.WaitForSingleObject.assert_called_once_with(handle,0);k.CloseHandle.assert_called_once_with(handle)
  else:k.CloseHandle.assert_not_called()
  return value
 def test_windows_alive_handle_closed(self):self.assertIs(self.kernel(),True)
 def test_windows_exited_handle_closed(self):self.assertIs(self.kernel(state=0),False)
 def test_windows_wait_failure_unknown(self):self.assertIsNone(self.kernel(state=0xFFFFFFFF))
 def test_windows_access_denied_unknown(self):self.assertIsNone(self.kernel(handle=0,error=5))
 def test_windows_pid_missing(self):self.assertIs(self.kernel(handle=0,error=87),False)
 def test_unknown_does_not_interrupt_or_write_job(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);f=root/'exports/abcd';f.mkdir(parents=True);jobs.save(f,{'id':'abcd','status':'rendering','progress':25,'created':0,'pid':123})
   before=(f/'job.json').read_bytes()
   with patch.object(jobs,'alive',return_value=None):r=jobs.read_job(root,'abcd')
   self.assertEqual(r['status'],'rendering');self.assertEqual(r['process_check'],'unknown');self.assertEqual(before,(f/'job.json').read_bytes());self.assertIn(r['status'],jobs.ACTIVE)
 @unittest.skipUnless(sys.platform=='win32','requires actual Windows')
 def test_windows_owned_live_and_exited_process(self):
  child=subprocess.Popen([sys.executable,'-c','import sys; sys.stdin.buffer.read(1)'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   with patch.object(jobs.os,'kill',side_effect=AssertionError('Windows must not signal')):
    for _ in range(30):self.assertIs(jobs.alive(child.pid),True);self.assertIsNone(child.poll())
   child.communicate(b'x',timeout=10);self.assertEqual(child.returncode,0);self.assertIs(jobs.alive(child.pid),False)
  finally:
   if child.poll() is None:child.communicate(b'x',timeout=10)

if __name__=='__main__':unittest.main()
