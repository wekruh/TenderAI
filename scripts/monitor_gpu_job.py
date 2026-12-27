"""Run one owned Windows job with fail-closed GPU and resource monitoring."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

GIB = 1024 ** 3
DEADLINE = datetime(2026, 12, 18, 5, 23, tzinfo=timezone.utc)


def telemetry(disk_path):
    import psutil
    result = subprocess.run(
        ['nvidia-smi', '--query-gpu=temperature.gpu,memory.used,memory.total',
         '--format=csv,noheader,nounits'], capture_output=True, text=True,
        timeout=5, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
    )
    devices = []
    for line in result.stdout.strip().splitlines():
        temp, used, total = [math.ceil(float(x.strip())) for x in line.split(',')]
        if temp <= 0 or used < 0 or total <= 0 or used > total:
            raise ValueError('Invalid GPU telemetry')
        devices.append({'temperature_c': temp, 'used_mib': used, 'total_mib': total})
    if not devices:
        raise ValueError('No GPU telemetry')
    return {'gpus': devices, 'ram_percent': psutil.virtual_memory().percent,
            'disk_free_bytes': shutil.disk_usage(disk_path).free}


def stop_reason(sample, now):
    if now >= DEADLINE:
        return 'deadline'
    if not sample.get('gpus'):
        return 'missing GPU telemetry'
    if any(g['temperature_c'] >= 85 for g in sample['gpus']):
        return 'GPU temperature'
    if sample['ram_percent'] > 90:
        return 'system RAM'
    if sample['disk_free_bytes'] <= 35 * GIB:
        return 'disk reserve'
    return None


class WindowsJob:
    """Kill all processes in the owned job when its handle closes."""
    def __init__(self, process):
        if os.name != 'nt':
            raise RuntimeError('Windows job objects required')
        from ctypes import wintypes as w
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
        kernel.CreateJobObjectW.restype = w.HANDLE
        kernel.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        kernel.CloseHandle.argtypes = [w.HANDLE]
        self.kernel = kernel
        self.handle = kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

        class BasicLimits(ctypes.Structure):
            _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                        ('LimitFlags', w.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                        ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', w.DWORD),
                        ('Affinity', ctypes.c_size_t), ('PriorityClass', w.DWORD), ('SchedulingClass', w.DWORD)]

        class Counters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in
                        ('ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
                         'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount')]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [('BasicLimitInformation', BasicLimits), ('IoInfo', Counters),
                        ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                        ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]

        info = ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        try:
            if not kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            if not kernel.AssignProcessToJobObject(self.handle, w.HANDLE(int(process._handle))):
                raise ctypes.WinError(ctypes.get_last_error())
        except BaseException:
            kernel.CloseHandle(self.handle)
            self.handle = None
            raise

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


def resume_suspended(process):
    """Resume the initial thread after the process is assigned to the job."""
    from ctypes import wintypes as w
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    class ThreadEntry(ctypes.Structure):
        _fields_ = [('dwSize', w.DWORD), ('cntUsage', w.DWORD), ('th32ThreadID', w.DWORD),
                    ('th32OwnerProcessID', w.DWORD), ('tpBasePri', w.LONG),
                    ('tpDeltaPri', w.LONG), ('dwFlags', w.DWORD)]
    kernel.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    kernel.Thread32First.argtypes = kernel.Thread32Next.argtypes = [w.HANDLE, ctypes.POINTER(ThreadEntry)]
    kernel.OpenThread.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenThread.restype = w.HANDLE
    kernel.ResumeThread.argtypes = [w.HANDLE]
    kernel.ResumeThread.restype = w.DWORD
    kernel.CloseHandle.argtypes = [w.HANDLE]
    snapshot = kernel.CreateToolhelp32Snapshot(4, 0)  # TH32CS_SNAPTHREAD
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = ThreadEntry()
        entry.dwSize = ctypes.sizeof(entry)
        more = kernel.Thread32First(snapshot, ctypes.byref(entry))
        while more:
            if entry.th32OwnerProcessID == process.pid:
                thread = kernel.OpenThread(2, False, entry.th32ThreadID)
                if not thread:
                    raise ctypes.WinError(ctypes.get_last_error())
                try:
                    if kernel.ResumeThread(thread) == 0xFFFFFFFF:
                        raise ctypes.WinError(ctypes.get_last_error())
                    return
                finally:
                    kernel.CloseHandle(thread)
            more = kernel.Thread32Next(snapshot, ctypes.byref(entry))
        raise RuntimeError('Suspended process thread not found')
    finally:
        kernel.CloseHandle(snapshot)


def main():
    global DEADLINE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration-minutes', type=int,
                        help='Set a fresh deadline for this job, from 1 to 60 minutes')
    parser.add_argument('--log', type=Path, required=True, help='New telemetry JSONL file')
    parser.add_argument('--disk', type=Path, required=True, help='Existing path on output drive')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.duration_minutes is not None:
        if not 1 <= args.duration_minutes <= 60:
            parser.error('--duration-minutes must be between 1 and 60')
        DEADLINE = datetime.now(timezone.utc) + timedelta(minutes=args.duration_minutes)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command or os.name != 'nt':
        parser.error('A Windows command is required')
    with args.log.open('x', encoding='utf-8', buffering=1) as log:
        def sample_and_check():
            sample = telemetry(args.disk)
            now = datetime.now(timezone.utc)
            reason = stop_reason(sample, now)
            log.write(json.dumps({'utc': now.isoformat(), **sample, 'stop_reason': reason}) + '\n')
            if reason:
                raise RuntimeError(reason)
        process = job = None
        try:
            sample_and_check()
            process = subprocess.Popen(command, creationflags=0x00000004)  # CREATE_SUSPENDED
            job = WindowsJob(process)
            resume_suspended(process)
            while process.poll() is None:
                sample_and_check()
                time.sleep(5)
            return process.returncode
        except BaseException as exc:
            log.write(json.dumps({'error': repr(exc)}) + '\n')
            print(f'Monitor stopped owned job: {exc}', file=sys.stderr)
            return 1
        finally:
            if job:
                job.close()
            if process and process.poll() is None:
                process.kill()
                process.wait()


if __name__ == '__main__':
    raise SystemExit(main())
