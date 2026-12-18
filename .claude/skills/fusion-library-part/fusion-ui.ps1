# Drives Fusion's window with Windows UI Automation and user32. Nothing to install. Run with pwsh 7.
# Every click checks that Fusion is in front and owns the point; otherwise it throws and sends nothing.
#   -Do wins | tree | find -Name N [-Type Button]     look only
#   -Do shot -Out F.png [-Text 'x,y,w,h']             screenshot (pixels are screen minus x,y); refused if another app covers it
#   -Do wait [-Max 600]                               wait until the user has brought Fusion to the front (seconds)
#   -Do click|dclick|rclick -Name N -Type T                  refuses unless exactly one match
#   -Do menu -Name N -Type T -Text 'Menu item'        right-click and choose, in one go
#   -Do savewait -Name PKG -Text LIB                after Finish: answer both save dialogs, wait for the library
#   -Do clickxy -X -Y ; -Do wheel -X -Y -Max -12      for controls with no name
#   -Do search -Text NAME                             click the Content Manager's search box, wait 1 s, type NAME (isolates one item)
#   -Do type -Name OLD -Text NEW                      replace OLD with NEW in the focused text box that holds OLD
#   -Do invoke -Name N                                trigger a menu item by name; for popup menus, which click refuses
#   -Do fill -Text values.json                        {"fieldId": "8.8 mm"} into an open command dialog
param([string]$Do='tree',[string]$Name='',[string]$Type='',[int]$X=0,[int]$Y=0,[string]$Out='',[int]$Max=400,[string]$Text='')
$ErrorActionPreference = 'Stop'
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
 [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h,uint flag);
 [DllImport("user32.dll")] public static extern bool GetCursorPos(out PT point);
 public static bool OnTarget(int x,int y,IntPtr h){
   PT point;
   return GetCursorPos(out point) && point.X==x && point.Y==y &&
     (GetAncestor(WindowFromPoint(point),2)==h || GetAncestor(WindowFromPoint(point),3)==h) && GetForegroundWindow()==h;
 }
 public struct PT{public int X,Y;}
 public static uint PidAt(int x,int y){PT p;p.X=x;p.Y=y;uint o;GetWindowThreadProcessId(WindowFromPoint(p),out o);return o;}
 public struct R{public int L,T,Ri,B;}
 public delegate bool P(IntPtr h,IntPtr l);
 [DllImport("user32.dll")] public static extern bool EnumWindows(P p,IntPtr l);
 public static List<string> Wins(uint pid){var o=new List<string>();EnumWindows((h,l)=>{uint p;GetWindowThreadProcessId(h,out p);if(p==pid&&IsWindowVisible(h)){var a=new StringBuilder(300);var c=new StringBuilder(200);GetWindowText(h,a,300);GetClassName(h,c,200);R r;GetWindowRect(h,out r);o.Add(h+" | "+c+" | "+a+" | "+r.L+","+r.T+","+(r.Ri-r.L)+"x"+(r.B-r.T));}return true;},IntPtr.Zero);return o;}
}
'@
[void][W]::SetProcessDpiAwarenessContext([IntPtr](-4))
$processes=@(Get-Process Fusion360 | Where-Object MainWindowHandle -ne 0)
if($processes.Count -ne 1){throw 'Expected exactly one Fusion window process'}
$p=$processes[0]
if(-not $p){throw 'Fusion is not running'}
$A=[System.Windows.Automation.AutomationElement]
function Roots{ $c=New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty,$p.Id); $A::RootElement.FindAll('Children',$c) }
function Show($e){ try{$c=$e.Current;$r=$c.BoundingRectangle; '{0} | {1} | {2} | {3} | {4},{5} {6}x{7} | en={8}' -f $c.ControlType.ProgrammaticName.Replace('ControlType.',''),$c.Name,$c.AutomationId,$c.ClassName,$r.X,$r.Y,$r.Width,$r.Height,$c.IsEnabled}catch{} }
function Find{ foreach($r in Roots){ foreach($e in $r.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){ try{$c=$e.Current}catch{continue}; if($c.Name -like $Name -and ($Type -eq '' -or $c.ControlType.ProgrammaticName -eq "ControlType.$Type")){$e} } } }
function Get-FusionWindow {
  $handle=[W]::GetForegroundWindow()
  $owner=0
  [void][W]::GetWindowThreadProcessId($handle,[ref]$owner)
  if($owner -ne $p.Id){throw 'Fusion lost focus. No input sent.'}
  $handle
}
function Get-ActiveRoot {
  $script:targetWindow=Get-FusionWindow
  $A::FromHandle($script:targetWindow)
}
function Assert-TargetPoint([int]$cx,[int]$cy) {
  if(-not [W]::OnTarget($cx,$cy,$script:targetWindow)){throw 'Window or cursor moved. Input stopped.'}
}
function Click([int]$cx,[int]$cy,[string]$b='L'){
  if(-not $script:targetWindow){$script:targetWindow=Get-FusionWindow}
  if((Get-FusionWindow) -ne $script:targetWindow -or [W]::PidAt($cx,$cy) -ne $p.Id){throw 'Wrong input target'}
  [void][W]::SetCursorPos($cx,$cy)
  Start-Sleep -Milliseconds 150
  Assert-TargetPoint $cx $cy
  if($b -eq 'R'){[W]::mouse_event(8,0,0,0,0);[W]::mouse_event(16,0,0,0,0)}
  else{[W]::mouse_event(2,0,0,0,0);[W]::mouse_event(4,0,0,0,0)}
  "clicked $b $cx,$cy"
}
function Get-Matches($root,$label,$kind){
  foreach($element in $root.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){
    $c=$element.Current
    if($c.Name -ceq $label -and (-not $kind -or $c.ControlType.ProgrammaticName -eq "ControlType.$kind") -and
       $c.IsEnabled -and -not $c.IsOffscreen -and $c.BoundingRectangle.Width -gt 0){$element}
  }
}
function One {
  $items=@(Get-Matches (Get-ActiveRoot) $Name $Type)
  if($items.Count -ne 1){throw "Expected one visible '$Name', found $($items.Count)"}
  $items[0]
}
function Send-FieldInput($field,$value){
  if((Get-FusionWindow) -ne $script:targetWindow -or -not $field.Current.HasKeyboardFocus){throw 'Field lost focus'}
  [System.Windows.Forms.SendKeys]::SendWait($value)
  Start-Sleep -Milliseconds 60
}
function Get-Edits($root){ $root.FindAll('Descendants',(New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit))) }
function Get-Value($e){ $o=$null; if($e.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$o)){$o.Current.Value} }
# More than one box can claim focus, so the first letter is sent alone and must arrive in the right one.
function Set-Box($e,[string]$new){
  if($new -notmatch '^[A-Za-z0-9._-]+$'){throw 'Only letters, digits, dot, dash and underscore can be typed'}
  Send-FieldInput $e '^a'; Send-FieldInput $e $new.Substring(0,1); Start-Sleep -m 250
  if((Get-Value $e) -cne $new.Substring(0,1)){throw "The first letter did not arrive; the box holds '$(Get-Value $e)'"}
  if($new.Length -gt 1){Send-FieldInput $e $new.Substring(1)}
  Start-Sleep -m 600
  if((Get-Value $e) -cne $new){throw "The box holds '$(Get-Value $e)'"}
  "box: '$new'"
}
switch($Do){
 'wait'{ $t=Get-Date; $n=0; $limit=if($PSBoundParameters.ContainsKey('Max')){$Max}else{600}
   while($n -lt 5){ if([W]::GetForegroundWindow() -eq $p.MainWindowHandle){$n++}else{$n=0}
     if(((Get-Date)-$t).TotalSeconds -gt $limit){throw 'Fusion did not come to the front'}; Start-Sleep -m 700 }
   'Fusion is in front' }
 # Click, wait 1 second, then type. Never Ctrl+A here: sent before the box has the cursor it selects the
 # drawing, and the letters that follow run as shortcuts (seen 2026-12-17, it opened PTH Pad Array).
 'search'{ if($Text -notmatch '^[A-Za-z0-9._-]+$'){throw 'Only letters, digits, dot, dash and underscore can be typed'}
   $boxes=@(Get-Edits (Get-ActiveRoot) | Where-Object {$_.Current.AutomationId -match 'ContentManager' -and -not $_.Current.IsOffscreen})
   if($boxes.Count -ne 1){throw "Expected one Content Manager search box, found $($boxes.Count)"}
   $box=$boxes[0]; $r=$box.Current.BoundingRectangle; [void](Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2)); Start-Sleep -m 1000
   if(-not $box.Current.HasKeyboardFocus){ [void](Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2)); Start-Sleep -m 1000 }
   if(-not $box.Current.HasKeyboardFocus){throw 'The search box did not take the cursor. Nothing typed.'}
   $old=[string](Get-Value $box)
   if($old.Length){ Send-FieldInput $box '{END}'; Send-FieldInput $box ('{BACKSPACE '+$old.Length+'}'); Start-Sleep -m 400
     if([string](Get-Value $box)){throw "Could not clear the search box; it holds '$(Get-Value $box)'"} }
   foreach($ch in $Text.ToCharArray()){ Send-FieldInput $box ([string]$ch) }
   Start-Sleep -m 600
   if((Get-Value $box) -cne $Text){throw "The search box holds '$(Get-Value $box)'"}
   "search: '$Text'" }
 'type'{ $boxes=@(Get-Edits (Get-ActiveRoot) | Where-Object {$_.Current.HasKeyboardFocus -and (Get-Value $_) -ceq $Name})
   if($boxes.Count -ne 1){throw "Expected one focused box holding '$Name', found $($boxes.Count)"}; Set-Box $boxes[0] $Text }
 'invoke'{ $c=New-Object System.Windows.Automation.PropertyCondition($A::NameProperty,$Name)
   $hits=@(foreach($r in Roots){$r.FindAll('Descendants',$c)}) | Where-Object {-not $_.Current.IsOffscreen -and $_.Current.ControlType.ProgrammaticName -eq 'ControlType.MenuItem'}
   $hits=@($hits); if($hits.Count -ne 1){throw "Expected one menu item '$Name', found $($hits.Count)"}
   $hits[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke(); "invoked $Name" }
 'click'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) }
 'dclick'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2); Start-Sleep -Milliseconds 90; Assert-TargetPoint ($r.X+$r.Width/2) ($r.Y+$r.Height/2); [W]::mouse_event(2,0,0,0,0); [W]::mouse_event(4,0,0,0,0) }
 'savewait'{ $pkg=$Name; $lib=$Text; if(-not $pkg -or -not $lib){throw 'savewait needs -Name package and -Text library'}; $t=Get-Date; $quiet=0; $saved=$false
   $acknowledged=$false
   while(((Get-Date)-$t).TotalSeconds -lt 90){
     Start-Sleep -Milliseconds 700
     try{
       $root=Get-ActiveRoot
       $unsaved=@(Get-Matches $root 'Unsaved changes' 'Text')
       $description=@(Get-Matches $root 'Description:' 'Text')
     }catch{ if("$_" -notmatch 'Unrecognized error|FindAll'){throw}; $quiet=0; continue }   # the window was closing: look again
     if($unsaved.Count+$description.Count -gt 1){throw 'Ambiguous save dialog'}
     if($unsaved.Count -or $description.Count){
       $quiet=0
       if($script:targetWindow -eq $p.MainWindowHandle){throw 'Cannot isolate save dialog'}
       if([W]::GetAncestor($script:targetWindow,3) -ne $p.MainWindowHandle){throw 'Unexpected dialog owner'}
       if($unsaved.Count){
         if($saved){throw 'Repeated Save prompt'}
         $labels=@($root.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition) |
           Where-Object { -not $_.Current.IsOffscreen -and $_.Current.Name.Contains("unsaved changes to $pkg will be discarded") })
         if($labels.Count -ne 1){throw 'Package identity uncertain'}
         $button='Save'
       } else {
         if(-not $saved -or $acknowledged){throw 'Unexpected version prompt'}
         $button='Ok'
       }
       $buttons=@(Get-Matches $root $button 'Button')
       if($buttons.Count -ne 1){throw "Ambiguous $button button"}
       $r=$buttons[0].Current.BoundingRectangle
       Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2)
       if($button -eq 'Save'){$saved=$true}else{$acknowledged=$true}
       continue
     }
     if($script:targetWindow -eq $p.MainWindowHandle -and $root.Current.IsEnabled -and
        $root.Current.Name -cmatch ('^'+[regex]::Escape($lib)+'(?=\s|\*|$).*Autodesk Fusion') -and
        (-not $saved -or $acknowledged)){
       $quiet++
       if($quiet -ge 3){"Library visible. Verify document ID and saved version through the API."; return}
     }else{$quiet=0}
   }
   throw 'timed out waiting for the library; look at a screenshot, send no API call' }
 'rclick'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) 'R' }
 'menu'{ $r=(One).Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) 'R'; $script:Name=$Text; $script:Type='Button'; $t=Get-Date; $m=$null
   while(-not $m -and ((Get-Date)-$t).TotalSeconds -lt 12){ Start-Sleep -m 200; $matchesFound=@(Get-Matches (Get-ActiveRoot) $Name $Type)
     if($matchesFound.Count -gt 1){throw 'Ambiguous menu item'}
     $m=$matchesFound[0] }
   if(-not $m){throw "menu item '$Text' did not appear"}; $r=$m.Current.BoundingRectangle; Click ($r.X+$r.Width/2) ($r.Y+$r.Height/2) }
 'wheel'{ $script:targetWindow=Get-FusionWindow; if([W]::PidAt($X,$Y) -ne $p.Id){throw 'not Fusion'}; [void][W]::SetCursorPos($X,$Y); Start-Sleep -m 150; 1..([math]::Abs($Max))|%{Assert-TargetPoint $X $Y; [W]::mouse_event(0x800,0,0,[math]::Sign($Max)*120,0);Start-Sleep -m 60}; 'scrolled' }
 'fill'{ $v=Get-Content $Text -Raw | ConvertFrom-Json; $h=@{}
   foreach($r in (Get-ActiveRoot)){ foreach($e in $r.FindAll('Descendants',(New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit)))){ $id=$e.Current.AutomationId; if($id -match 'QTLineEdit_([A-Za-z0-9]+)_[^.]*$'){ $key=$Matches[1]
     if($e.Current.IsOffscreen -or -not $e.Current.IsEnabled){continue}
     if($h.ContainsKey($key)){throw "Duplicate field $key"}
     $h[$key]=$e } } }
   foreach($k in $v.PSObject.Properties){ if([string]$k.Value -notmatch '^\d+(\.\d+)?( mm)?$'){throw "Invalid numeric value for $($k.Name)"}
     if(-not $h[$k.Name]){ throw "no field $($k.Name); nothing filled" } }
   foreach($k in $v.PSObject.Properties){ $r=$h[$k.Name].Current.BoundingRectangle; [void](Click ($r.X+30) ($r.Y+$r.Height/2)); Start-Sleep -m 150
     Send-FieldInput $h[$k.Name] '^a'
     Send-FieldInput $h[$k.Name] ([string]$k.Value)
     Send-FieldInput $h[$k.Name] '{TAB}'
     "$($k.Name) = $($k.Value)"
   }
 }
 'clickxy'{ Click $X $Y }
 'keys'{ throw 'Use a scoped field action instead of arbitrary keystrokes' }
 'wins'{ "pid $($p.Id) responding $($p.Responding) fg $([W]::GetForegroundWindow()) main $($p.MainWindowHandle) iconic $([W]::IsIconic($p.MainWindowHandle))"; [W]::Wins($p.Id); [System.Windows.Forms.Screen]::AllScreens|%{"screen $($_.Bounds)"} }
 'tree'{ $n=0; foreach($r in Roots){ foreach($e in $r.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){ if($n++ -ge $Max){break}; Show $e } } }
 'find'{ Find | select -First $Max | %{ Show $_ } }
 'shot'{ $r=New-Object W+R; if($Text){$v=$Text -split ',';$r.L=$v[0];$r.T=$v[1];$r.Ri=[int]$v[0]+[int]$v[2];$r.B=[int]$v[1]+[int]$v[3]}else{[void][W]::GetWindowRect($p.MainWindowHandle,[ref]$r)}
   $covered=0; for($i=$r.L+12;$i -lt $r.Ri-12;$i+=40){for($j=$r.T+12;$j -lt $r.B-12;$j+=40){if([W]::PidAt($i,$j) -ne $p.Id){$covered++}}}
   if($covered){throw "Another app covers Fusion at $covered points. No screenshot taken."}
   $b=New-Object Drawing.Bitmap(($r.Ri-$r.L),($r.B-$r.T)); $g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($r.L,$r.T,0,0,$b.Size); $b.Save($Out); "origin $($r.L),$($r.T) size $($b.Width)x$($b.Height)" }
}


