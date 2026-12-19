' Dikte sunucusunu pencere acmadan baslatir (Baslangic kisayolu ve "Dikte" kisayolu bunu calistirir).
' Cikti: data\dikte-sunucu.log. Gorunur pencereyle calistirmak icin start.bat.
' Sunucu beklenmedik kapanirsa en fazla 3 kez yeniden baslatilir.
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
If Not fso.FolderExists(dir & "\data") Then fso.CreateFolder(dir & "\data")
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = dir
cmd = "cmd.exe /c set ""PATH=%USERPROFILE%\.local\bin;%PATH%""&& set PYTHONIOENCODING=utf-8&& set PYTHONUNBUFFERED=1&& uv run --no-dev python -m server.main > data\dikte-sunucu.log 2>&1"
For i = 1 To 4
  t0 = Timer
  sh.Run cmd, 0, True
  ' 10 sn'den kisa surduyse (port dolu, ayar hatasi) tekrar denemenin anlami yok
  If Abs(Timer - t0) < 10 Then Exit For
  WScript.Sleep 3000
Next
