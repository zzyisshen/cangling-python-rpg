@echo off
chcp 65001 >nul
cd /d "C:\Users\zhangzhiyuan\DoubaoWork\chats\2026-12-24\new-chat-3"
title Python Level 2 Game
py -3 game.py
if errorlevel 1 python game.py
echo.
pause
