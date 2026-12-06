Option Explicit

Dim shell, fso, root, companion, launcher, command
Dim candidates, pythonCommand, started, exitCode
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
companion = root & "\skills\programmer-workflow\scripts\companion.py"
launcher = root & "\scripts\kimi_open_settings.py"

If Not fso.FileExists(companion) Or Not fso.FileExists(launcher) Then
  MsgBox "The complete plugin package is missing. Reinstall Programmer Workflow.", 16, "Programmer Workflow"
  WScript.Quit 1
End If

candidates = Array("py -3", "python", "python3")
started = False
For Each pythonCommand In candidates
  Err.Clear
  On Error Resume Next
  command = pythonCommand & " """ & launcher & """"
  exitCode = shell.Run(command, 0, True)
  If Err.Number = 0 Then
    started = True
    Exit For
  End If
Next

If started And exitCode <> 0 Then
  MsgBox "The settings service could not be started. Run Open-Settings.cmd for the detailed error.", 16, "Programmer Workflow"
  WScript.Quit exitCode
End If

If Not started Then
  MsgBox "Python 3.8+ was not found. Install Python or the Python Launcher, then try Open-Settings.cmd for diagnostics.", 16, "Programmer Workflow"
  WScript.Quit 1
End If
