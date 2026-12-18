using System;
using System.IO;
using System.Diagnostics;
using System.Threading;
public static class Host {
 public static void Pump(Stream src, Stream dst) { byte[] b=new byte[8192]; int n; while((n=src.Read(b,0,b.Length))>0) {dst.Write(b,0,n); dst.Flush();} } public static int Main(string[] args) {
  var home=AppDomain.CurrentDomain.BaseDirectory;
  if(args.Length<1 || args[0] != File.ReadAllText(Path.Combine(home,"extension-origin.txt")).Trim()) return 3;
  string p=File.ReadAllText(Path.Combine(home,"windows-python.txt")).Trim();
  string script=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"reader.py");
  var s=new ProcessStartInfo(p,"-u \""+script+"\"");
  s.UseShellExecute=false;s.CreateNoWindow=true;
  s.RedirectStandardInput=true;s.RedirectStandardOutput=true;s.RedirectStandardError=true;
  using(var child=Process.Start(s)){
   child.BeginErrorReadLine();
   var feed=new Thread(()=>{try{Pump(Console.OpenStandardInput(),child.StandardInput.BaseStream);}catch{}finally{try{child.StandardInput.Close();}catch{}}});
   feed.IsBackground=true;feed.Start();
   try{Pump(child.StandardOutput.BaseStream,Console.OpenStandardOutput());}catch{}
   child.WaitForExit();return child.ExitCode;
  }
 }
}
