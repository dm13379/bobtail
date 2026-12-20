using System.Globalization;
using Microsoft.Diagnostics.Tracing;
using Microsoft.Diagnostics.Tracing.Parsers.Kernel;

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
using var source = new ETWTraceEventSource(args[0]);
int pid = int.Parse(args[1]);
using var output = new StreamWriter(args[2]);
var kernel = source.Kernel;
double start = double.NaN;
var active = false;
var threads = new HashSet<int>();
var onCpu = new Dictionary<int, int>();
var pending = new HashSet<ulong>();
var reads = new Dictionary<ulong, int>();
var names = new Dictionary<ulong, string>();

long Us(TraceEvent e) => (long)Math.Round((e.TimeStampRelativeMSec - start) * 1000);
bool Target(TraceEvent e) => active && (e.ProcessID == pid || threads.Contains(e.ThreadID));

static string Resource(string path)
{
    const string game = @"\Crusader Kings II\";
    int i = path.IndexOf(game, StringComparison.OrdinalIgnoreCase);
    if (i < 0) return path == "" ? "unknown" : "external";
    string root = path[..i].EndsWith(@"\Paradox Interactive", StringComparison.OrdinalIgnoreCase)
        ? "profile" : "game";
    return root + "/" + path[(i + game.Length)..].Replace('\\', '/').ToLowerInvariant();
}

kernel.ProcessStart += e =>
{
    if (e.ProcessID != pid || !Path.GetFileName(e.ImageFileName).Equals("CK2game.exe", StringComparison.OrdinalIgnoreCase)) return;
    if (!double.IsNaN(start)) throw new InvalidDataException("PID repeats. Capture one launch per trace.");
    start = e.TimeStampRelativeMSec;
    active = true;
    output.WriteLine($"start\t{start}\t{e.TimeStamp.ToUniversalTime():O}");
};
kernel.ProcessStop += e =>
{
    if (active && e.ProcessID == pid)
    {
        output.WriteLine($"end\t{Us(e)}");
        active = false;
    }
};
void Load(ImageLoadTraceData e)
{
    if (e.ProcessID == pid || e.ImageBase > long.MaxValue)
        output.WriteLine($"module\t{e.ImageBase:x}\t{e.ImageSize}\t{Path.GetFileName(e.FileName)}");
}
kernel.ImageLoad += Load;
kernel.ImageDCStart += Load;
kernel.ThreadStart += e =>
{
    if (active && e.ProcessID == pid)
    {
        threads.Add(e.ThreadID);
        output.WriteLine($"thread\t{Us(e)}\t{e.ThreadID}\t{e.Win32StartAddr:x}");
    }
};
kernel.ThreadStop += e =>
{
    if (active && threads.Remove(e.ThreadID)) output.WriteLine($"exit\t{Us(e)}\t{e.ThreadID}");
};
kernel.ThreadCSwitch += e =>
{
    onCpu[e.ProcessorNumber] = e.NewThreadID;
    if (!active) return;
    if (threads.Contains(e.OldThreadID))
        output.WriteLine($"out\t{Us(e)}\t{e.OldThreadID}\t{e.OldThreadState}\t{(int)e.OldThreadWaitReason}");
    if (threads.Contains(e.NewThreadID))
        output.WriteLine($"in\t{Us(e)}\t{e.NewThreadID}\t{e.ProcessorNumber}");
};
kernel.DispatcherReadyThread += e =>
{
    if (!active || !threads.Contains(e.AwakenedThreadID)) return;
    int tid = onCpu.GetValueOrDefault(e.ProcessorNumber, -1);
    string context = ((int)e.Flags & 1) != 0 ? "dpc" : threads.Contains(tid) ? "game_on_cpu" :
                     tid == 0 ? "idle_on_cpu" : tid == -1 ? "unknown" : "other_on_cpu";
    output.WriteLine($"ready\t{Us(e)}\t{e.AwakenedThreadID}\t{context}\t{tid}");
};
kernel.PerfInfoSample += e =>
{
    if (Target(e)) output.WriteLine($"sample\t{Us(e)}\t{e.ThreadID}\t{e.InstructionPointer:x}");
};
kernel.StackWalkStack += e =>
{
    if (!Target(e)) return;
    long at = (long)Math.Round((e.EventTimeStampRelativeMSec - start) * 1000);
    output.Write($"stack\t{at}\t{e.ThreadID}");
    for (int i = 0; i < e.FrameCount; ++i) output.Write($"\t{e.InstructionPointer(i):x}");
    output.WriteLine();
};
kernel.FileIOCreate += e =>
{
    if (!Target(e)) return;
    string name = Resource(e.FileName);
    names[e.FileObject] = name;
    pending.Add(e.IrpPtr);
    output.WriteLine($"open\t{Us(e)}\t{e.ThreadID}\t{e.IrpPtr:x}\t{name}");
};
kernel.FileIOClose += e => names.Remove(e.FileObject);
kernel.FileIORead += e =>
{
    if (!Target(e)) return;
    pending.Add(e.IrpPtr);
    string name = names.TryGetValue(e.FileObject, out var known) ? known : Resource(e.FileName);
    output.WriteLine($"read\t{Us(e)}\t{e.ThreadID}\t{e.IrpPtr:x}\t{name}\t{e.IoSize}\t{e.Offset}\t{e.IoFlags}");
};
kernel.FileIOOperationEnd += e =>
{
    if (pending.Remove(e.IrpPtr)) output.WriteLine($"done\t{Us(e)}\t{e.IrpPtr:x}\t{e.NtStatus}");
};
kernel.DiskIOReadInit += e =>
{
    if (Target(e)) reads[e.Irp] = e.ThreadID;
};
kernel.DiskIORead += e =>
{
    if (!active) return;
    bool issued = reads.Remove(e.Irp, out int tid);
    string name = Resource(e.FileName);
    if (issued || Target(e) || name.Contains('/'))
        output.WriteLine($"disk\t{Us(e)}\t{(issued ? tid : Target(e) ? e.ThreadID : -1)}\t{name}\t{e.TransferSize}\t{e.ElapsedTimeMSec}");
};
kernel.MemoryHardFault += e =>
{
    if (Target(e)) output.WriteLine($"fault\t{Us(e)}\t{e.ThreadID}\t{Resource(e.FileName)}\t{e.ByteCount}\t{e.ElapsedTimeMSec}");
};
source.Process();
if (source.EventsLost != 0) throw new InvalidDataException($"Lost {source.EventsLost} events.");
if (double.IsNaN(start)) throw new InvalidDataException("No matching process start.");
output.WriteLine($"trace_end\t{(source.SessionEndTimeRelativeMSec - start) * 1000}");
