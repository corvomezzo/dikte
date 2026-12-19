' Baslat menusundeki "Dikte" kisayolu: sunucu kapaliysa gizli baslatir, sonra telefonu baglama sayfasini acar.
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
url = "http://127.0.0.1:8080/pc"

Function Acik()
  On Error Resume Next
  Set x = CreateObject("MSXML2.ServerXMLHTTP.6.0")
  x.setTimeouts 1000, 1000, 2000, 2000
  x.Open "GET", url, False
  x.Send
  Acik = (Err.Number = 0 And x.Status = 200)
  On Error GoTo 0
End Function

If Not Acik() Then
  sh.Run "wscript.exe """ & dir & "\start-gizli.vbs""", 0, False
  For i = 1 To 90
    WScript.Sleep 2000
    If Acik() Then Exit For
  Next
End If
If Acik() Then
  sh.Run url
Else
  MsgBox "Dikte sunucusu acilamadi. Ayrinti: " & dir & "\data\dikte-sunucu.log", 48, "Dikte"
End If
