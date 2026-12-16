# Drives Fusion's window with Windows UI Automation and user32. Nothing to install. Run with pwsh 7.
# Every click checks that Fusion is in front and owns the point; otherwise it throws and sends nothing.
#   -Do wins | tree | find -Name N [-Type Button]     look only
#   -Do shot -Out F.png [-Text 'x,y,w,h']             screenshot (pixels are screen minus x,y)
#   -Do click|dclick|rclick -Name N -Type T                  refuses unless exactly one match
#   -Do menu -Name N -Type T -Text 'Menu item'        right-click and choose, in one go
#   -Do savewait -Name PKG -Text LIB                after Finish: answer both save dialogs, wait for the library
#   -Do clickxy -X -Y ; -Do wheel -X -Y -Max -12      for controls with no name
#   -Do fill -Text values.json                        {"fieldId": "8.8 mm"} into an open command dialog
param([string]$Do='tree',[string]$Name='',[string]$Type='',[int]$X=0,[int]$Y=0,[string]$Out='',[int]$Max=400,[string]$Text='')
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Drawing,System.Windows.Forms
Add-Type @'
using System;using System.Runtime.InteropServices;using System.Text;using System.Collections.Generic;
public static class W{
 [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr v);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int n);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,int x,int y,int d,IntPtr e);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h,StringBuilder s,int n);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h,out R r);
 [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(PT p);
 public struct PT{public int X,Y;}
 public static uint PidAt(int x,int y){PT p;p.X=x;p.Y=y;uint o;GetWindowThreadProcessId(WindowFromPoint(p),out o);return o;}
 public struct R{public int L,T,Ri,B;}
 public delegate bool P(IntPtr h,IntPtr l);
 [DllImport("user32.dll")] public static extern bool EnumWindows(P p,IntPtr l);
 public static List<string> Wins(uint pid){var o=new List<string>();EnumWindows((h,l)=>{uint p;GetWindowThreadProcessId(h,out p);if(p==pid&&IsWindowVisible(h)){var a=new StringBuilder(300);var c=new StringBuilder(200);GetWindowText(h,a,300);GetClassName(h,c,200);R r;GetWindowRect(h,out r);o.Add(h+" | "+c+" | "+a+" | "+r.L+","+r.T+","+(r.Ri-r.L)+"x"+(r.B-r.T));}return true;},IntPtr.Zero);return o;}
}
'@
[void][W]::SetProcessDpiAwarenessContext([IntPtr](-4))
$p=Get-Process Fusion360 | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1
if(-not $p){throw 'Fusion is not running'}
$A=[System.Windows.Automation.AutomationElement]
function Roots{ $c=New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty,$p.Id); $A::RootElement.FindAll('Children',$c) }
function Show($e){ try{$c=$e.Current;$r=$c.BoundingRectangle; '{0} | {1} | {2} | {3} | {4},{5} {6}x{7} | en={8}' -f $c.ControlType.ProgrammaticName.Replace('ControlType.',''),$c.Name,$c.AutomationId,$c.ClassName,$r.X,$r.Y,$r.Width,$r.Height,$c.IsEnabled}catch{} }
function Find{ foreach($r in Roots){ foreach($e in $r.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){ try{$c=$e.Current}catch{continue}; if($c.Name -like $Name -and ($Type -eq '' -or $c.ControlType.ProgrammaticName -eq "ControlType.$Type")){$e} } } }
function Front{ if([W]::IsIconic($p.MainWindowHandle)){[void][W]::ShowWindow($p.MainWindowHandle,9)}
 $f=0; [void][W]::GetWindowThreadProcessId([W]::GetForegroundWindow(),[ref]$f); if($f -ne $p.Id){ $w=New-Object -ComObject WScript.Shell; [void]$w.AppActivate($p.Id); Start-Sleep -m 400; [void][W]::SetForegroundWindow($p.MainWindowHandle); Start-Sleep -m 400; [void][W]::GetWindowThreadProcessId([W]::GetForegroundWindow(),[ref]$f) }
 if($f -ne $p.Id){throw 'Fusion is not in front; nothing sent'} }
function Click([int]$cx,[int]$cy,[string]$b='L'){ Front; if([W]::PidAt($cx,$cy) -ne $p.Id){throw "point $cx,$cy is not Fusion; nothing clicked"}
 [void][W]::SetCursorPos($cx,$cy); Start-Sleep -m 150; if($b -eq 'R'){[W]::mouse_event(8,0,0,0,0);[W]::mouse_event(16,0,0,0,0)}else{[W]::mouse_event(2,0,0,0,0);[W]::mouse_event(4,0,0,0,0)}; "clicked $b $cx,$cy" }
function One{ $m=@(Find | ?{ $_.Current.BoundingRectangle.Width -gt 0 }); if($m.Count -eq 0){throw "no element '$Name' $Type"}; if($m.Count -gt 1){ $m|%{Show $_}; throw "$($m.Count) matches for '$Name'; nothing clicked" }; $m[0] }
switch($Do){
 'click'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) }
 'dclick'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2); Start-Sleep -m 90; [W]::mouse_event(2,0,0,0,0); [W]::mouse_event(4,0,0,0,0) }
 'savewait'{ $pkg=$Name; $lib=$Text; if(-not $pkg -or -not $lib){throw 'savewait needs -Name package and -Text library'}; $t=Get-Date; $quiet=0; $saved=$false
   function Has($n,$ty){ $script:Name=$n; $script:Type=$ty; @(Find | ?{ $_.Current.BoundingRectangle.Width -gt 0 }) }
   function Hit($e){ $r=$e.Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) }
   while(((Get-Date)-$t).TotalSeconds -lt 90){ Start-Sleep -m 700
     if(@(Has 'Unsaved changes' 'Text').Count){ $quiet=0
       if(-not @(Has "*unsaved changes to $pkg will be discarded*" 'Text').Count){throw "the save prompt is not about $pkg; nothing clicked"}
       $k=@(Has 'Save' 'Button'); if($k.Count -ne 1){throw "$($k.Count) Save buttons; nothing clicked"}; Hit $k[0]; $saved=$true; 'answered: Unsaved changes -> Save'; Start-Sleep 1; continue }
     if(@(Has 'Description:' 'Text').Count){ $quiet=0
       if(-not $saved){throw 'a version-description dialog is open that this run did not cause; nothing clicked'}
       $k=@(Has 'Ok' 'Button'); if($k.Count -ne 1){throw "$($k.Count) Ok buttons; nothing clicked"}; Hit $k[0]; 'answered: version description -> Ok'; Start-Sleep 1; continue }
     if([W]::Wins($p.Id) -match ('\| '+[regex]::Escape($lib)+'.*Autodesk Fusion')){ $quiet++; if($quiet -ge 3){ "clear after $([int]((Get-Date)-$t).TotalSeconds) s: no save dialog, $lib is in front"; return } } else { $quiet=0 } }
   throw 'timed out waiting for the library; look at a screenshot, send no API call' }
 'rclick'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) 'R' }
 'menu'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) 'R'; $script:Name=$Text; $script:Type='Button'; $t=Get-Date; $m=$null
   while(-not $m -and ((Get-Date)-$t).TotalSeconds -lt 5){ Start-Sleep -m 200; $m=@(Find)[0] }
   if(-not $m){throw "menu item '$Text' did not appear"}; $r=$m.Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) }
 'wheel'{ Front; if([W]::PidAt($X,$Y) -ne $p.Id){throw 'not Fusion'}; [void][W]::SetCursorPos($X,$Y); Start-Sleep -m 150; 1..([math]::Abs($Max))|%{[W]::mouse_event(0x800,0,0,[math]::Sign($Max)*120,0);Start-Sleep -m 60}; 'scrolled' }
 'fill'{ $v=Get-Content $Text -Raw | ConvertFrom-Json; $h=@{}
   foreach($r in Roots){ foreach($e in $r.FindAll('Descendants',(New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit)))){ $id=$e.Current.AutomationId; if($id -match 'QTLineEdit_([A-Za-z0-9]+)_[^.]*$'){ $h[$Matches[1]]=$e } } }
   foreach($k in $v.PSObject.Properties){ if(-not $h[$k.Name]){ throw "no field $($k.Name); nothing filled" } }
   foreach($k in $v.PSObject.Properties){ $r=$h[$k.Name].Current.BoundingRectangle; [void](Click ($r.X+30) ($r.Y+$r.Height/2)); Start-Sleep -m 150
     Front; [System.Windows.Forms.SendKeys]::SendWait('^a'); Start-Sleep -m 60; [System.Windows.Forms.SendKeys]::SendWait($k.Value); Start-Sleep -m 60; [System.Windows.Forms.SendKeys]::SendWait('{TAB}'); Start-Sleep -m 150; "$($k.Name) = $($k.Value)" } }
 'clickxy'{ Click $X $Y }
 'keys'{ Front; [System.Windows.Forms.SendKeys]::SendWait($Text); "sent keys" }
 'wins'{ "pid $($p.Id) responding $($p.Responding) fg $([W]::GetForegroundWindow()) main $($p.MainWindowHandle) iconic $([W]::IsIconic($p.MainWindowHandle))"; [W]::Wins($p.Id); [System.Windows.Forms.Screen]::AllScreens|%{"screen $($_.Bounds)"} }
 'tree'{ $n=0; foreach($r in Roots){ foreach($e in $r.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){ if($n++ -ge $Max){break}; Show $e } } }
 'find'{ Find | select -First $Max | %{ Show $_ } }
 'shot'{ $r=New-Object W+R; if($Text){$v=$Text -split ',';$r.L=$v[0];$r.T=$v[1];$r.Ri=[int]$v[0]+[int]$v[2];$r.B=[int]$v[1]+[int]$v[3]}else{[void][W]::GetWindowRect($p.MainWindowHandle,[ref]$r)}; $b=New-Object Drawing.Bitmap(($r.Ri-$r.L),($r.B-$r.T)); $g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($r.L,$r.T,0,0,$b.Size); $b.Save($Out); "origin $($r.L),$($r.T) size $($b.Width)x$($b.Height)" }
}


