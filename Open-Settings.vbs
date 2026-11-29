Option Explicit

Dim shell, fso, root, companion, quickUrl, command
Dim candidates, pythonCommand, attempt, started
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
quickUrl = "http://127.0.0.1:8765/quick?host=kimi"

Function QuickReady()
  Dim http, location
  On Error Resume Next
  QuickReady = False
  Err.Clear
  Set http = CreateObject("WinHttp.WinHttpRequest.5.1")
  If Err.Number <> 0 Then Exit Function
  http.SetTimeouts 500, 500, 300, 500
  http.Option(6) = False
  http.Open "GET", quickUrl, False
  http.Send
  If Err.Number <> 0 Then Exit Function
  If http.Status <> 302 Then Exit Function
  location = http.GetResponseHeader("Location")
  If Err.Number = 0 And Left(location, Len("/?host=kimi#token=")) = "/?host=kimi#token=" Then QuickReady = True
  Set http = Nothing
End Function

Sub OpenSettings()
  On Error Resume Next
  Err.Clear
  shell.Run quickUrl, 1, False
  If Err.Number <> 0 Then
    MsgBox "The settings service is running, but the browser could not be opened. Open this URL manually: " & quickUrl, 48, "Programmer Workflow"
  End If
End Sub

If QuickReady() Then
  OpenSettings
  WScript.Quit
End If

companion = root & "\skills\programmer-workflow\scripts\companion.py"
If Not fso.FileExists(companion) Then
  MsgBox "companion.py was not next to this launcher. Reinstall the complete plugin package.", 16, "Programmer Workflow"
  WScript.Quit 1
End If

candidates = Array("py -3", "python", "python3")
started = False
On Error Resume Next
For Each pythonCommand In candidates
  Err.Clear
  command = pythonCommand & " """ & companion & """ settings --host kimi --workspace """ & root & """ --port 8765"
  shell.Run command, 0, False
  If Err.Number = 0 Then
    started = True
    For attempt = 1 To 50
      If QuickReady() Then
        OpenSettings
        WScript.Quit
      End If
      WScript.Sleep 100
    Next
  End If
Next

If started Then
  MsgBox "The settings service did not become ready. Port 8765 may be occupied, or Python reported an error. Run Open-Settings.cmd for the detailed error.", 16, "Programmer Workflow"
Else
  MsgBox "Python 3.8+ was not found. Install Python or the Python Launcher, then try again. You can also run Open-Settings.cmd for diagnostics.", 16, "Programmer Workflow"
End If
WScript.Quit 1
