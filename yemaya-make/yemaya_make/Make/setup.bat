@ECHO OFF

ECHO ---------- %0 ----------
ECHO.

IF "%REGISTER_SIZE%" EQU "" (
  IF "%PROCESSOR_ARCHITECTURE%" EQU "AMD64" (
    SET REGISTER_SIZE=64
  ) ELSE (
    SET REGISTER_SIZE=32
  )
)

IF "%REGISTER_SIZE%" EQU "64" (
  IF "%MINGW64%" EQU "" (
    ECHO Environment variable MINGW64 not defined!
    GOTO End
  )
  SET MINGW_PATH=%MINGW64%
) ELSE (
  IF "%MINGW32%" EQU "" (
    ECHO Environment variable MINGW32 not defined!
    GOTO End
  )
  SET MINGW_PATH=%MINGW32%
)

ECHO %REGISTER_SIZE% bits architecture
ECHO.

IF "%1" EQU "" (
  ECHO Turn debug mode on.
  SET DEBUG=yes
  SET SUBDIR=\debug\bin
) ELSE (
  IF "%1" EQU "debug" (
    ECHO Turn debug mode on.
    SET DEBUG=yes
    SET SUBDIR=\debug\bin
  ) ELSE (
    IF "%1" EQU "nodebug" (
      ECHO Turn debug mode off.
      SET DEBUG=no
      SET SUBDIR=\bin
    ) ELSE (
      IF "%1" EQU "make" (
        IF "%DEBUG%" EQU "" (
          ECHO Environment must be initialized: tape "%0 <debug|nodebug>".
          GOTO End
        )
      ) ELSE (
        ECHO Invalid paramater!
        GOTO End
      )
    )
  )
)

IF "%1" NEQ "make" (
  IF "%SAVED_PATH%" EQU "" (
    ECHO Save original PATH variable.
    FOR /F "delims=" %%I IN ('ECHO "%PATH%"') DO SET SAVED_PATH=%%~I
  ) ELSE (
    FOR /F "delims=" %%I IN ('ECHO "%SAVED_PATH%"') DO SET PATH=%%~I
  )
)

SETLOCAL ENABLEDELAYEDEXPANSION

SET DIRS= & FOR /D %%D IN (*) DO @(
  IF EXIST "%%D\Makefile" (
    IF "%1" EQU "make" (
      PUSHD %%D
      make %2
      POPD
    ) ELSE (
      ECHO %CD%\%%D%SUBDIR% ajoutée au PATH.
      SET DIRS=!DIRS!;%CD%\%%D%SUBDIR%
    )
  )
)

ENDLOCAL & IF "%1" NEQ "make" SET PATH=%MINGW_PATH%\bin;C:\GTK32\bin;%PATH%;%DIRS%

SET MAKE_CMD=@make --no-print-directory -f %~dp0Makefile "TARGET_DEPS=$^"

<NUL (set /P z=set GTK_CFLAGS=) > var.bat
pkg-config --cflags gtk+-3.0 > val.bat
COPY var.bat + val.bat cmd.bat
CALL cmd.bat
<NUL (set /P z=set GTK_LDFLAGS=) > var.bat
pkg-config --libs gtk+-3.0 > val.bat
COPY var.bat + val.bat cmd.bat
CALL cmd.bat
DEL var.bat val.bat cmd.bat

:End
ECHO.
ECHO ---------------------------
ECHO.
