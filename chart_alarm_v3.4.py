"""
Chart Alarm v3.5_perfect_mouse - 안정성 패치판 (로그/동기화 추가 수정)
- ENTRY/EXIT 상세 로그 추가 (진입/손절/익절 값)
- ENTRY 성공 후 최소 홀드 타임 적용으로 즉시 재진입 방지
- EXIT 실행 전후 분석 로그 강화
- 기타 주문 중복/롤백 로직 강화
- 추가: 분석 로그 중복 출력 방지 및 HOLDING 상태 동기화 패치
"""

try:
    from PIL import ImageGrab
    HAS_PIL = True
except:
    HAS_PIL = False

import cv2
import numpy as np
import os
import time
import threading
import tkinter as tk
from tkinter import ttk
from collections import deque, defaultdict
from datetime import datetime

import win32gui
import win32con
import win32api

# =============================================================================
# 좌표 설정
# =============================================================================
OCR_REGIONS = {
    "O":      (113, 153, 50, 12),  # 시가 (Open)
    "H":      (113, 166, 50, 12),  # 고가 (High)
    "L":      (113, 179, 50, 12),  # 저가 (Low)
    "C":      (113, 193, 50, 12),  # 종가 (Close)
    "EMS20":  (113, 218, 50, 12),  # 지수이동평균 20
    "EMS50":  (113, 231, 50, 12),  # 지수이동평균 50
    "EMS200": (113, 245, 50, 12),  # 지수이동평균 200
    "RSI14":  (113, 307, 38, 17),  # RSI 14
}

OCRMATCH_THRESHOLD = 10000

# =============================================================================
# 템플릿 로드 엔진
# =============================================================================
templates_by_size = defaultdict(dict)
templates_raw = {}

if not os.path.exists("digits"):
    os.makedirs("digits")

for fname in os.listdir("digits"):
    parts = fname.split("_")
    if len(parts) < 2: continue
    digit = parts[1].split(".")[0]
    img = cv2.imread(os.path.join("digits", fname), cv2.IMREAD_GRAYSCALE)
    if img is not None:
        templates_raw[digit] = img

def get_resized_templates(w, h):
    size_key = (w, h)
    if size_key not in templates_by_size:
        for digit, template in templates_raw.items():
            try:
                resized = cv2.resize(template, (w, h), interpolation=cv2.INTER_AREA)
                templates_by_size[size_key][digit] = resized
            except: pass
    return templates_by_size[size_key]

def recognize_fast(frame, mode="price"):
    if frame is None or len(frame.shape) < 2: return None
    try:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        threshold_val = 120
        _, th = cv2.threshold(gray, threshold_val, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        digits = []
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if h < 7 or w < 2 or w > 16: continue
            roi = gray[y:y+h, x:x+w]
            templates_sized = get_resized_templates(w, h)
            best = None
            best_score = float('inf')
            for digit, temp_r in templates_sized.items():
                diff = cv2.norm(roi, temp_r, cv2.NORM_L2)
                if diff < best_score:
                    best_score = diff
                    best = digit
            if best is not None and best_score < OCRMATCH_THRESHOLD:
                digits.append((x, best))

        if not digits: return None
        digits.sort(key=lambda d: d[0])
        s = "".join(d for _, d in digits if d.isdigit())
        if not s: return None

        try:
            if mode == "v20":
                if len(s) <= 2: return float(s)
                return float(s[:-2] + "." + s[-2:])
            else:
                if len(s) <= 4: return float(s)
                return float(s[:-2] + "." + s[-2:])
        except: return None
    except: return None


# =============================================================================
# HTS 자동 매매 주문 집행 엔진 (마우스 절대 좌표 타격 버전)
# =============================================================================
class HTSOrderManager:
    def __init__(self, dry_run=True):
        # dry_run=True 이면 실제 마우스 클릭을 수행하지 않고 로그만 남깁니다.
        self.dry_run = dry_run
        self.target_title = "Samo v2.8.48 - 빠른주문 - 나스닥 9월물 NQU26 (2026.09) - [모의] 조석만 모의투자"
        
        # 대표님 정밀 추출 마우스 타격 절대 좌표 고정 연산
        self.SHORT_X = 1016
        self.SHORT_Y = 1259
        self.LONG_X = 1611
        self.LONG_Y = 1261

    def find_hts_window(self):
        hwnd = win32gui.FindWindow(None, self.target_title)
        if hwnd == 0:
            def enum_windows_callback(h, extra):
                if win32gui.IsWindowVisible(h):
                    title = win32gui.GetWindowText(h)
                    if "Samo v2.8.48" in title and "빠른주문" in title: extra.append(h)
                return True
            hwnds = []
            win32gui.EnumWindows(enum_windows_callback, hwnds)
            if hwnds: return hwnds[0]
        return hwnd

    def execute_order(self, signal_type, gui_log_callback=None):
        # 신속 테스트 안전모드: dry_run이면 클릭 없이 성공으로 처리(로그만 남김)
        if self.dry_run:
            if gui_log_callback:
                gui_log_callback(f"[DRY_RUN] HTS 주문 시뮬레이션: {signal_type}", "blue")
            return True

        hwnd = self.find_hts_window()
        if hwnd == 0:
            if gui_log_callback: gui_log_callback("[주문 실패] HTS 빠른주문 창을 찾을 수 없습니다.", "red")
            return False
        try:
            if win32gui.IsIconic(hwnd): 
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            
            win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.05)
            win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
            
            time.sleep(0.2)  
            win32gui.SendMessage(hwnd, win32con.WM_MOUSEACTIVATE, hwnd, win32con.MA_ACTIVATE)
            
            if signal_type == 'BUY':
                target_x, target_y = self.LONG_X, self.LONG_Y
            else:
                target_x, target_y = self.SHORT_X, self.SHORT_Y
                
            win32api.SetCursorPos((target_x, target_y))
            time.sleep(0.05)  
            
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, target_x, target_y, 0, 0)
            time.sleep(0.08)  
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, target_x, target_y, 0, 0)
            
            if gui_log_callback: 
                gui_log_callback(f"[주문 완수] HTS {signal_type} 마우스 좌표 절대 타격 완료 (X:{target_x}, Y:{target_y}) ✓", "blue")
            return True
        except Exception as e:
            if gui_log_callback: gui_log_callback(f"[주문 오류] {e}", "red")
            return False    


# =============================================================================
# OCR 데이터 수집 모듈 (간이 노이즈 필터 포함)
# =============================================================================
class OCRCollector:
    def __init__(self):
        self.last_values = {'close': None, 'rsi': None, 'ema200': None, 'open': None, 'high': None, 'low': None}
    
    def get_value(self, frame, region, mode="price"):
        if frame is None: return None
        left, top, w, h = region
        try:
            if frame.shape[0] < top + h or frame.shape[1] < left + w: return None
            crop = frame[top:top+h, left:left+w]
            return recognize_fast(crop, mode)
        except: return None
    
    def collect(self, frame):
        try:
            new_close = self.get_value(frame, OCR_REGIONS['C'], "price")
            new_rsi = self.get_value(frame, OCR_REGIONS['RSI14'], "v20")
            new_ema200 = self.get_value(frame, OCR_REGIONS['EMS200'], "price")
            
            # 간이 안정화: 이전 값과 큰 차이(스파이크)는 일시 무시
            # RSI: 갑작스러운 8pt 이상 변화는 무시
            if new_rsi is not None and self.last_values['rsi'] is not None:
                if abs(new_rsi - self.last_values['rsi']) > 8.0:
                    new_rsi = None

            # Close: 상대 변화가 2% 이상이면 일시 무시 (자산/틱 단위에 따라 조정 필요)
            if new_close is not None and self.last_values['close'] is not None:
                prev = self.last_values['close']
                if prev != 0 and abs(new_close - prev) / max(1.0, abs(prev)) > 0.02:
                    if abs(new_close - prev) > 200:
                        new_close = None

            # 기타 값들에 대해선 단순 대입
            if new_close is not None: self.last_values['close'] = new_close
            if new_rsi is not None: self.last_values['rsi'] = new_rsi
            if new_ema200 is not None: self.last_values['ema200'] = new_ema200

            # 보조값들
            v_open = self.get_value(frame, OCR_REGIONS['O'], "price")
            v_high = self.get_value(frame, OCR_REGIONS['H'], "price")
            v_low = self.get_value(frame, OCR_REGIONS['L'], "price")
            if v_open is not None: self.last_values['open'] = v_open
            if v_high is not None: self.last_values['high'] = v_high
            if v_low is not None: self.last_values['low'] = v_low

            return self.last_values
        except: 
            return self.last_values


# =============================================================================
# 전략 및 롤링 윈도우형 실시간 VWAP 연산 내부 코어 엔진
# =============================================================================
class ConditionBasedSignalGenerator:
    def __init__(self):
        self.rsi_history = deque(maxlen=100)
        self.price_history = deque(maxlen=100)
        
        self.vwap_window = deque(maxlen=100) 
        self.current_vwap = 0.0
        
        # [RSI 평활화 변수]
        self.rsi_ema = 50.0  # 초기값
        self.ema_alpha = 0.1 # 0.1~0.5 사이 조절 (값이 작을수록 부드러워짐)
        
        self.position = None          
        self.entry_price = 0.0        
        self.dynamic_stop_loss = 0.0
        self.dynamic_take_profit = 0.0
        self.pending_exit_order = None

        # [상태 메시지 및 트레일링 관리]
        self.status_message = "대기 중"   
        self.trailing_active = False  

        self.last_signal_time = 0.0
        self.signal_cooldown = 7.0  
        self.last_analysis = {}
        
        # 진입 확인(confirmation)
        self.confirm_counts = {'BUY':0, 'SELL':0}
        self.confirm_threshold = 3    # 연속 프레임 확인 임계치

        self.match_status = {k: "❌" for k in [
            "long_rsi_50", "long_rsi_rev", "long_rsi_low", "long_p_low", "long_vwap",
            "short_rsi_50", "short_rsi_rev", "short_rsi_high", "short_p_high", "short_vwap"
        ]}
        self.last_analysis = {}
    
    def calculate_internal_vwap(self, close):
        if close is not None:
            if len(self.price_history) < 2:
                fake_volume = 1.0
            else:
                fake_volume = abs(close - self.price_history[-2]) + 1.0
            
            self.vwap_window.append((close, fake_volume))
            
            total_pv = sum(p * v for p, v in self.vwap_window)
            total_v = sum(v for p, v in self.vwap_window)
            
            if total_v > 0:
                self.current_vwap = total_pv / total_v
            else:
                self.current_vwap = close

    def update_history(self, close, rsi):
        if close is not None and rsi is not None:
            self.price_history.append(close)
            self.rsi_history.append(rsi)
            
            self.calculate_internal_vwap(close)
            
            if len(self.rsi_history) >= 35:
                historical_prices = list(self.price_history)[:-7]
                historical_rsis = list(self.rsi_history)[:-7]
                if historical_rsis:
                    self.confirmed_swing_low_rsi = min(historical_rsis)
                    self.confirmed_swing_high_rsi = max(historical_rsis)
                else:
                    self.confirmed_swing_low_rsi = None
                    self.confirmed_swing_high_rsi = None

                if historical_prices:
                    self.confirmed_swing_low_price = min(historical_prices)
                    self.confirmed_swing_high_price = max(historical_prices)
                else:
                    self.confirmed_swing_low_price = None
                    self.confirmed_swing_high_price = None
    
    def detect_rsi_reversal(self):
        if len(self.rsi_history) < 8: return None
        recent_rsi = list(self.rsi_history)[-8:]
        min_rsi, max_rsi = min(recent_rsi), max(recent_rsi)
        current_rsi = recent_rsi[-1]
        
        if recent_rsi.index(min_rsi) < 5 and current_rsi > (min_rsi + 3.0): return "upward_reversal"
        if recent_rsi.index(max_rsi) < 5 and current_rsi < (max_rsi - 3.0): return "downward_reversal"
        return None

    def is_rsi_choppy_range(self):
        if len(self.rsi_history) < 25: return False
        return all(45 <= r <= 55 for r in list(self.rsi_history)[-25:])
    
    def is_price_rsi_sideways(self):
        if len(self.price_history) < 20 or len(self.rsi_history) < 20: return False
        recent_p = list(self.price_history)[-20:]
        recent_r = list(self.rsi_history)[-20:]
        p_vol = (max(recent_p) - min(recent_p)) / (sum(recent_p)/20)
        return p_vol < 0.0008 and (max(recent_r) - min(recent_r)) < 8.0

    def generate(self, close, rsi, is_forced_mode=False):
        # 0. 데이터 업데이트 및 RSI 평활화 (가장 먼저 실행)
        if rsi is not None:
            # RSI EMA 평활화 적용
            self.rsi_ema = (rsi * self.ema_alpha) + (self.rsi_ema * (1 - self.ema_alpha))
        self.update_history(close, rsi)
        
        # 변동성 계산 (트레일링 스탑용)
        vol = np.std(list(self.price_history)[-20:]) if len(self.price_history) >= 20 else 10.0
        vol = max(vol, 2.0)  # 최소 변동성 보장
        
        # [상호 배제 시스템] 수동 감시 모드
        if is_forced_mode:
            self.last_analysis = {'status': 'FORCED_LOCKON', 'close': close, 'rsi': rsi}
            # 강제 모드에서는 자동 진입 로직을 동결(외부에서 강제로 진입시킴)
            return None
            
        # 1. 🔄 포지션 보유 시: [유동적 트레일링 익절 및 본절 보호]
        if self.position is not None:
            # 롱 포지션 대응
            if self.position == 'LONG':
                # [유동 대응] 수익 50% 도달 시 본절가 상향
                if not self.trailing_active and close >= self.entry_price + (self.dynamic_take_profit - self.entry_price) * 0.5:
                    self.dynamic_stop_loss = self.entry_price
                    self.trailing_active = True
                    self.status_message = "🛡️ 본절 보호 모드 작동"
                
                # 손절/익절 판단
                if close <= self.dynamic_stop_loss:
                    self.pending_exit_order = 'SELL'
                    self.last_analysis = {'status': 'EXIT_LONG', 'reason': f'💥 지지선 붕괴 ({close:.2f})', 'entry': self.entry_price, 'sl': self.dynamic_stop_loss, 'tp': self.dynamic_take_profit}
                    return 'EXIT'
                if close >= self.dynamic_take_profit:
                    self.pending_exit_order = 'SELL'
                    self.last_analysis = {'status': 'EXIT_LONG', 'reason': f'🟢 목표 도달 ({close:.2f})', 'entry': self.entry_price, 'sl': self.dynamic_stop_loss, 'tp': self.dynamic_take_profit}
                    return 'EXIT'

                (truncated - file continued)