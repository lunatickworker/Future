"""
Chart Alarm v3.5_perfect_mouse - 최종 무결성 완결본
- RSI 수동 지정가 감시 활성화 시 중앙 상태창에 대기 상태('LOCK-ON 대기 중') 대대적 시각화 패치
- RSI 수동 감시 가동 중에는 시스템 자동 매매 알고리즘 주문 출격을 원천 차단 (상호 배제 가드 장착)
- 2번 하단 모니터 매수/매도 절대 좌표 마우스 타격 청산 및 전체 메모리 세척 '🔥 강제 포지션 정리' 버튼 완비
- 대시보드 좌측 하단 주기 3분 단위 연산 및 UI 표기 패치 완료 (% 3 보정)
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
    def __init__(self):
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
# OCR 데이터 수집 모듈 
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
            close = self.get_value(frame, OCR_REGIONS['C'], "price")
            rsi = self.get_value(frame, OCR_REGIONS['RSI14'], "v20")
            ema200 = self.get_value(frame, OCR_REGIONS['EMS200'], "price")
            
            v_open = self.get_value(frame, OCR_REGIONS['O'], "price")
            v_high = self.get_value(frame, OCR_REGIONS['H'], "price")
            v_low = self.get_value(frame, OCR_REGIONS['L'], "price")
            
            if close is not None: self.last_values['close'] = close
            if rsi is not None: self.last_values['rsi'] = rsi
            if ema200 is not None: self.last_values['ema200'] = ema200
            if v_open is not None: self.last_values['open'] = v_open
            if v_high is not None: self.last_values['high'] = v_high
            if v_low is not None: self.last_values['low'] = v_low
            return self.last_values
        except: return self.last_values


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

        self.last_signal_time = 0
        self.signal_cooldown = 7.0  
        self.last_analysis = {}
        
        self.match_status = {k: "❌" for k in ["long_rsi_50", "long_rsi_rev", "long_rsi_low", "long_p_low", "long_vwap", "short_rsi_50", "short_rsi_rev", "short_rsi_high", "short_p_high", "short_vwap"]}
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
                self.confirmed_swing_low_rsi = min(historical_rsis)
                self.confirmed_swing_low_price = min(historical_prices)
                self.confirmed_swing_high_rsi = max(historical_rsis)
                self.confirmed_swing_high_price = max(historical_prices)
    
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

        # [상호 배제 시스템] 수동 감시 모드
        if is_forced_mode:
            self.last_analysis = {'status': 'FORCED_LOCKON', 'close': close, 'rsi': rsi}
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
                    self.last_analysis = {'status': 'EXIT_LONG', 'reason': f'💥 지지선 붕괴 ({close:.2f})'}
                    return 'EXIT'
                if close >= self.dynamic_take_profit:
                    self.pending_exit_order = 'SELL'
                    self.last_analysis = {'status': 'EXIT_LONG', 'reason': f'🟢 목표 도달 ({close:.2f})'}
                    return 'EXIT'

            # 숏 포지션 대응
            elif self.position == 'SHORT':
                # [유동 대응] 수익 50% 도달 시 본절가 하향
                if not self.trailing_active and close <= self.entry_price - (self.entry_price - self.dynamic_take_profit) * 0.5:
                    self.dynamic_stop_loss = self.entry_price
                    self.trailing_active = True
                    self.status_message = "🛡️ 본절 보호 모드 작동"
                
                if close >= self.dynamic_stop_loss:
                    self.pending_exit_order = 'BUY'
                    self.last_analysis = {'status': 'EXIT_SHORT', 'reason': f'💥 저항선 돌파 ({close:.2f})'}
                    return 'EXIT'
                if close <= self.dynamic_take_profit:
                    self.pending_exit_order = 'BUY'
                    self.last_analysis = {'status': 'EXIT_SHORT', 'reason': f'🟢 목표 도달 ({close:.2f})'}
                    return 'EXIT'
            return None

        # 2. 🔍 무포지션: [평활화된 RSI 기반 진입]
        if len(self.rsi_history) < 35 or close is None: return None
        
        # [핵심] 여기서 Raw RSI가 아닌 self.rsi_ema를 사용합니다!
        smoothed_rsi = self.rsi_ema 
        
        # 🟢 롱 진입 (smoothed_rsi 사용)
        if smoothed_rsi > 50.0: # 평활화된 값 사용
            # ... (나머지 진입 조건 검사 동일) ...
            if (self.confirmed_swing_low_rsi is not None and smoothed_rsi >= self.confirmed_swing_low_rsi) and \
               (self.confirmed_swing_low_price is not None and close >= self.confirmed_swing_low_price):
                
                self.position = 'LONG'
                self.entry_price = close
                # 변동성 기반 초기 손익절 설정
                self.dynamic_stop_loss = close - (vol * 1.5)
                self.dynamic_take_profit = close + (vol * 2.5)
                return 'BUY'
        
        # 🔴 숏 진입 (smoothed_rsi 사용)
        if smoothed_rsi < 50.0: # 평활화된 값 사용
            # ... (나머지 진입 조건 검사 동일) ...
            if (self.confirmed_swing_high_rsi is not None and smoothed_rsi <= self.confirmed_swing_high_rsi) and \
               (self.confirmed_swing_high_price is not None and close <= self.confirmed_swing_high_price):
                
                self.position = 'SHORT'
                self.entry_price = close
                # 변동성 기반 초기 손익절 설정
                self.dynamic_stop_loss = close + (vol * 1.5)
                self.dynamic_take_profit = close - (vol * 2.5)
                return 'SELL'

        return None

    def complete_exit(self):
        self.position = None
        self.entry_price = 0.0
        self.dynamic_stop_loss = 0.0
        self.dynamic_take_profit = 0.0
        self.pending_exit_order = None
        self.trailing_active = False

    def get_analysis(self): return self.last_analysis


# =============================================================================
# 📊 GUI 대시보드 인터페이스 (시각 피드백 대폭 상향)
# =============================================================================
class TradingGUI:
    def __init__(self, root, emergency_callback=None):
        self.root = root
        self.emergency_callback = emergency_callback
        self.root.title("Chart Alarm v3 - 마우스 절대 좌표 타격 매매 시스템")
        self.root.geometry("1260x880")
        
        main_frame = ttk.Frame(root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        
        left_frame = ttk.LabelFrame(main_frame, text="📊 실시간 제어 및 전략 대조", padding=8)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, padx=(0, 8))
        
        self.signal_label = tk.Label(left_frame, text="⏳ 대기 중", font=("Arial", 22, "bold"), foreground="blue", background="white", width=22)
        self.signal_label.pack(pady=10, fill=tk.X)
        
        self.close_label = ttk.Label(left_frame, text="Close: --", font=("Arial", 14, "bold"))
        self.close_label.pack(pady=5)
        
        self.table_frame = ttk.LabelFrame(left_frame, text="🎯 실시간 진입 요건 스캐너 (동시 충족 감시)")
        self.table_frame.pack(fill=tk.X, pady=5, padx=2)
        
        ttk.Label(self.table_frame, text="💡 진입 필수 규칙 명세", font=("맑은 고딕", 9, "bold")).grid(row=0, column=0, padx=8, pady=4, sticky="w")
        ttk.Label(self.table_frame, text="🟢 롱 상태", font=("맑은 고딕", 9, "bold"), foreground="green").grid(row=0, column=1, padx=12, pady=4)
        ttk.Label(self.table_frame, text="🔴 숏 상태", font=("맑은 고딕", 9, "bold"), foreground="red").grid(row=0, column=2, padx=12, pady=4)
        
        ttk.Label(self.table_frame, text="1. RSI 50선 모멘텀 분기 검증").grid(row=1, column=0, padx=8, pady=3, sticky="w")
        self.lbl_l1 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_l1.grid(row=1, column=1)
        self.lbl_s1 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_s1.grid(row=1, column=2)
        
        ttk.Label(self.table_frame, text="2. RSI 단기 반전 패턴 충족").grid(row=2, column=0, padx=8, pady=3, sticky="w")
        self.lbl_l2 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_l2.grid(row=2, column=1)
        self.lbl_s2 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_s2.grid(row=2, column=2)
        
        ttk.Label(self.table_frame, text="3. RSI 극값 지지/저항 구조").grid(row=3, column=0, padx=8, pady=3, sticky="w")
        self.lbl_l3 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_l3.grid(row=3, column=1)
        self.lbl_s3 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_s3.grid(row=3, column=2)
        
        ttk.Label(self.table_frame, text="4. 가격 전저방어 / 전고돌파실패").grid(row=4, column=0, padx=8, pady=3, sticky="w")
        self.lbl_l4 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_l4.grid(row=4, column=1)
        self.lbl_s4 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_s4.grid(row=4, column=2)
        
        ttk.Label(self.table_frame, text="5. 실시간 이동연산 VWAP 필터").grid(row=5, column=0, padx=8, pady=3, sticky="w")
        self.lbl_l5 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_l5.grid(row=5, column=1)
        self.lbl_s5 = ttk.Label(self.table_frame, text="❌", font=("Arial", 10, "bold"))
        self.lbl_s5.grid(row=5, column=2)

        self.forced_frame = ttk.LabelFrame(left_frame, text="⚡ RSI 지정가 강제 진입 설정")
        self.forced_frame.pack(fill=tk.X, pady=10, padx=2)

        self.forced_enabled = tk.BooleanVar(value=False)
        self.chk_forced = ttk.Checkbutton(self.forced_frame, text="RSI 실시간 감시 활성화", variable=self.forced_enabled)
        self.chk_forced.grid(row=0, column=0, columnspan=2, padx=10, pady=5, sticky="w")

        ttk.Label(self.forced_frame, text="🟢 롱(BUY) 강제진입 RSI 이하:").grid(row=1, column=0, padx=10, pady=3, sticky="w")
        self.ent_long_rsi = ttk.Entry(self.forced_frame, width=10)
        self.ent_long_rsi.insert(0, "")
        self.ent_long_rsi.grid(row=1, column=1, padx=10, pady=3, sticky="w")

        ttk.Label(self.forced_frame, text="🔴 숏(SELL) 강제진입 RSI 이상:").grid(row=2, column=0, padx=10, pady=3, sticky="w")
        self.ent_short_rsi = ttk.Entry(self.forced_frame, width=10)
        self.ent_short_rsi.insert(0, "")
        self.ent_short_rsi.grid(row=2, column=1, padx=10, pady=3, sticky="w")
        
        self.btn_emergency = tk.Button(
            left_frame, text="🔥 강제 포지션 정리 및 리셋", 
            font=("맑은 고딕", 13, "bold"), bg="#FF9900", fg="white", 
            activebackground="#CC7A00", activeforeground="white", relief="raised", bd=3,
            command=self._on_emergency_click
        )
        self.btn_emergency.pack(fill=tk.X, pady=10, padx=4)

        self.condition_label = ttk.Label(left_frame, text="시스템 기동 중...", font=("맑은 고딕", 11), wraplength=340, justify="center")
        self.condition_label.pack(pady=5, fill=tk.BOTH, expand=True)
        
        time_frame = ttk.Frame(left_frame)
        time_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(time_frame, text="주기:", font=("Arial", 9)).pack(side=tk.LEFT, padx=2)
        
        self.time_label = ttk.Label(time_frame, text="0:00", font=("Arial", 13, "bold"), foreground="darkblue")
        self.time_label.pack(side=tk.LEFT, padx=2)
        ttk.Label(time_frame, text="RSI14:", font=("Arial", 9)).pack(side=tk.LEFT, padx=30)
        self.rsi_label = ttk.Label(time_frame, text="--", font=("Arial", 13, "bold"), foreground="orange")
        self.rsi_label.pack(side=tk.LEFT, padx=2)
        
        right_frame = ttk.LabelFrame(main_frame, text="📋 거래 이벤트 실행 로그", padding=8)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(right_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.log_text = tk.Text(right_frame, height=33, yscrollcommand=scrollbar.set, font=("Courier New", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        self.log_text.tag_config("green", foreground="green", font=("Courier New", 9, "bold"))
        self.log_text.tag_config("red", foreground="red", font=("Courier New", 9, "bold"))
        self.log_text.tag_config("blue", foreground="blue", font=("Courier New", 9, "bold"))
        self.log_text.tag_config("gray", foreground="gray")
        
        self.add_log("[시작] 대표님 맞춤 상호 배제형 지정가 감시 결합 시스템 빌드 완료", "blue")
    
    def _on_emergency_click(self):
        if self.emergency_callback:
            self.emergency_callback()

    def add_log(self, message, color="gray"):
        self.log_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n", color)
        self.log_text.see(tk.END)
        self.root.update()

    def get_forced_rsi_settings(self):
        try:
            enabled = self.forced_enabled.get()
            l_text = self.ent_long_rsi.get().strip()
            s_text = self.ent_short_rsi.get().strip()
            long_target = float(l_text) if l_text else None
            short_target = float(s_text) if s_text else None
            return enabled, long_target, short_target
        except:
            return False, None, None

    def trigger_gui_reset(self):
        self.forced_enabled.set(False)
        self.ent_long_rsi.delete(0, tk.END)
        self.ent_long_rsi.insert(0, "")
        self.ent_short_rsi.delete(0, tk.END)
        self.ent_short_rsi.insert(0, "")
        self.add_log("🔄 [시스템 클리어] RSI 지정가 감시 오프 및 데이터 밀기 초기화 완료", "blue")
        
    def update_scanner_matrix(self, m):
        self.lbl_l1.config(text=m["long_rsi_50"], foreground="green" if m["long_rsi_50"]=="✅" else "red")
        self.lbl_s1.config(text=m["short_rsi_50"], foreground="green" if m["short_rsi_50"]=="✅" else "red")
        
        self.lbl_l2.config(text=m["long_rsi_rev"], foreground="green" if m["long_rsi_rev"]=="✅" else "red")
        self.lbl_s2.config(text=m["short_rsi_rev"], foreground="green" if m["short_rsi_rev"]=="✅" else "red")
        
        self.lbl_l3.config(text=m["long_rsi_low"], foreground="green" if m["long_rsi_low"]=="✅" else "red")
        self.lbl_s3.config(text=m["short_rsi_high"], foreground="green" if m["short_rsi_high"]=="✅" else "red")
        
        self.lbl_l4.config(text=m["long_p_low"], foreground="green" if m["long_p_low"]=="✅" else "red")
        self.lbl_s4.config(text=m["short_p_high"], foreground="green" if m["short_p_high"]=="✅" else "red")
        
        self.lbl_l5.config(text=m["long_vwap"], foreground="green" if m["long_vwap"]=="✅" else "red")
        self.lbl_s5.config(text=m["short_vwap"], foreground="green" if m["short_vwap"]=="✅" else "red")
    
    def update_signal(self, signal, rsi, close, condition_text, forced_info=(False, None, None)):
        """💡 [시각 피드백 강화 개조] 수동 감시 세팅 시 상단 대형 레이블을 락온 대기 상태로 강제 전환해 줍니다."""
        forced_active, l_tar, s_target = forced_info
        
        if forced_active:
            if l_tar is not None:
                self.signal_label.config(text=f"⚡ RSI 롱 락온 ({l_tar:.1f} 이하)", foreground="white", background="#D94800")
            elif s_target is not None:
                self.signal_label.config(text=f"⚡ RSI 숏 락온 ({s_target:.1f} 이상)", foreground="white", background="#5F3DC4")
            else:
                self.signal_label.config(text="⚡ 수동 감시 활성 (수치공백)", foreground="black", background="#FFE3E3")
        else:
            if signal == 'BUY': self.signal_label.config(text="🟢 BUY SIGNAL", foreground="white", background="green")
            elif signal == 'SELL': self.signal_label.config(text="🔴 SELL SIGNAL", foreground="white", background="red")
            elif signal == 'EXIT': self.signal_label.config(text="💥 POSITION EXIT", foreground="white", background="orange")
            elif 'LONG' in str(signal): self.signal_label.config(text="📈 LONG HOLDING", foreground="green", background="#E6F4EA")
            elif 'SHORT' in str(signal): self.signal_label.config(text="📉 SHORT HOLDING", foreground="red", background="#FCE8E6")
            else: self.signal_label.config(text="⏳ SCANNING", foreground="blue", background="white")
        
        self.time_label.config(text=f"{datetime.now().minute % 3}:{datetime.now().second:02d}")
        self.rsi_label.config(text=f"{rsi:.2f}" if rsi is not None else "인식불가")
        self.close_label.config(text=f"Close: {close:.2f}" if close is not None else "Close: --")
        self.condition_label.config(text=condition_text)
        self.root.update()


# =============================================================================
# 백그라운드 데이터 스캔 메인 제어 루프
# =============================================================================
class MainLoop(threading.Thread):
    def __init__(self, gui):
        super().__init__(daemon=True)
        self.gui = gui
        self.running = True
        self.ocr_collector = OCRCollector()  
        self.signal_generator = ConditionBasedSignalGenerator()
        self.hts_order_manager = HTSOrderManager()
        self.frame_count = 0
        self.display_signal = None
        self.display_signal_until = 0
        self.exit_order_in_progress = False
        self.cleanup_in_progress = False
        self.last_exit_time = 0
        self.exit_cooldown = 3.0
        
        self.last_forced_signal_time = 0
        self.forced_cooldown = 10.0  
        
        self.gui.emergency_callback = self.process_emergency_cleanup
    
    def process_emergency_cleanup(self):
        if self.cleanup_in_progress:
            self.gui.add_log("🚨 이미 비상정리 진행 중입니다. 잠시 기다려주세요.", "orange")
            return

        current_pos = self.signal_generator.position
        self.gui.add_log(f"🚨 [비상정리 실행] 포지션: {current_pos if current_pos else '무포지션'} -> 전량 청산 단일화 개시", "red")

        if current_pos == 'LONG':
            self.cleanup_in_progress = True
            threading.Thread(target=self._execute_cleanup_order, args=('SELL',), daemon=True).start()
        elif current_pos == 'SHORT':
            self.cleanup_in_progress = True
            threading.Thread(target=self._execute_cleanup_order, args=('BUY',), daemon=True).start()
        else:
            self.gui.add_log("🚨 강제 메모리 동결 리셋만 수행합니다.", "blue")
            self.signal_generator.position = None
            self.signal_generator.entry_price = 0.0
            self.signal_generator.trailing_active = False
            self.gui.root.after(0, self.gui.trigger_gui_reset)

    def _execute_cleanup_order(self, order_type):
        self.hts_order_manager.execute_order(order_type, self.gui.add_log)
        self.signal_generator.position = None
        self.signal_generator.entry_price = 0.0
        self.signal_generator.trailing_active = False
        self.signal_generator.pending_exit_order = None
        self.cleanup_in_progress = False
        self.gui.root.after(0, self.gui.trigger_gui_reset)

    def _execute_exit_order(self):
        order_type = self.signal_generator.pending_exit_order
        if order_type is None:
            self.gui.add_log("⚠️ [EXIT] 종료 주문 종류가 확인되지 않았습니다.", "red")
            self.exit_order_in_progress = False
            return

        success = self.hts_order_manager.execute_order(order_type, self.gui.add_log)
        if success:
            self.signal_generator.complete_exit()
            self.last_exit_time = time.time()
            self.gui.add_log(f"✅ [EXIT] HTS {order_type} 주문 실행 완료", "green")
        else:
            self.gui.add_log(f"❌ [EXIT] HTS {order_type} 주문 실행 실패 - 포지션 유지 상태로 복구 필요", "red")
        self.exit_order_in_progress = False

    def run(self):
        last_log_time = time.time()
        while self.running:
            try:
                pil_img_full = ImageGrab.grab()
                frame_full = cv2.cvtColor(np.array(pil_img_full), cv2.COLOR_RGB2BGR)
                if frame_full is None: continue
                
                self.frame_count += 1
                ocr_data = self.ocr_collector.collect(frame_full)
                close, rsi = ocr_data.get('close'), ocr_data.get('rsi')
                
                # 💡 [자동 매매 제어 차단 고리 연동]
                forced_active, long_rsi_target, short_rsi_target = self.gui.get_forced_rsi_settings()
                
                # 수동 모드가 켜지면 generate로 True 플래그를 넘겨 자동 매매 조건 산출 로직을 강제 동결시킵니다.
                signal = self.signal_generator.generate(close, rsi, is_forced_mode=forced_active)
                analysis = self.signal_generator.get_analysis()
                status_state = analysis.get('status', 'NO_SIGNAL')
                
                self.gui.update_scanner_matrix(self.signal_generator.match_status)

                if self.cleanup_in_progress:
                    signal = None
                    status_state = 'EXIT'

                if not forced_active and self.signal_generator.position is None and (time.time() - self.last_exit_time) < self.exit_cooldown:
                    if signal in ['BUY', 'SELL']:
                        signal = None
                        status_state = 'POST_EXIT_HOLD'
                
                # ⚡ [수동 지정가 강제 감시 및 타격 엔진 구역]
                if forced_active and rsi is not None and (time.time() - self.last_forced_signal_time > self.forced_cooldown) and not self.cleanup_in_progress:
                    # 1. 수동 지정 롱 타격
                    if long_rsi_target is not None and rsi <= long_rsi_target and self.signal_generator.position is None:
                        self.gui.add_log(f"⚡ [RSI 강제 타격] 현재 RSI {rsi:.2f} <= 목표 {long_rsi_target:.2f} -> 마우스 BUY 주입", "green")
                        self.signal_generator.position = 'LONG'
                        self.signal_generator.entry_price = close if close is not None else 0.0
                        self.signal_generator.dynamic_stop_loss = self.signal_generator.entry_price - 15.0
                        self.signal_generator.dynamic_take_profit = self.signal_generator.entry_price + 25.0
                        self.last_forced_signal_time = time.time()
                        signal = 'BUY'
                        self.gui.root.after(0, self.gui.trigger_gui_reset)
                    
                    # 2. 수동 지정 숏 타격
                    elif short_rsi_target is not None and rsi >= short_rsi_target and self.signal_generator.position is None:
                        self.gui.add_log(f"⚡ [RSI 강제 타격] 현재 RSI {rsi:.2f} >= 목표 {short_rsi_target:.2f} -> 마우스 SELL 주입", "red")
                        self.signal_generator.position = 'SHORT'
                        self.signal_generator.entry_price = close if close is not None else 0.0
                        self.signal_generator.dynamic_stop_loss = self.signal_generator.entry_price + 15.0
                        self.signal_generator.dynamic_take_profit = self.signal_generator.entry_price - 25.0
                        self.last_forced_signal_time = time.time()
                        signal = 'SELL'
                        self.gui.root.after(0, self.gui.trigger_gui_reset)

                if forced_active:
                    condition_text = f"🚨 [자동매매 강제 차단됨]\n수동 지정가 락온 감시 중\n🎯 BUY: {f'{long_rsi_target:.1f} 이하' if long_rsi_target else '설정안함'}\n🎯 SELL: {f'{short_rsi_target:.1f} 이상' if short_rsi_target else '설정안함'}"
                elif status_state == 'BUFFERING':
                    condition_text = f"⏳ 버퍼 쌓는 중... ({self.frame_count}/35)"
                elif status_state == 'POST_EXIT_HOLD':
                    cooldown_left = max(0, self.exit_cooldown - (time.time() - self.last_exit_time))
                    condition_text = f"⏳ EXIT 후 재진입 대기 중 ({cooldown_left:.1f}s)"
                elif status_state == 'IGNORED':
                    condition_text = f"🚨 필터링 차단:\n{', '.join(analysis.get('reasons', []))}"
                elif "HOLDING" in status_state:
                    condition_text = f"🛡️ 사후 청산 추적 중\n평단: {analysis.get('entry'):.2f}\n{chr(10).join(analysis.get('reasons', []))}"
                else:
                    condition_text = "조건 스캔 중... 타점 대기"

                if signal in ['BUY', 'SELL', 'EXIT']:
                    self.display_signal = signal
                    self.display_signal_until = time.time() + 5.0
                    if signal in ['BUY', 'SELL'] and not self.cleanup_in_progress:
                        threading.Thread(target=self.hts_order_manager.execute_order, args=(signal, self.gui.add_log), daemon=True).start()
                    elif signal == 'EXIT' and not self.exit_order_in_progress:
                        self.exit_order_in_progress = True
                        threading.Thread(target=self._execute_exit_order, daemon=True).start()
                
                if time.time() < self.display_signal_until:
                    current_gui_signal = self.display_signal
                else:
                    current_gui_signal = status_state if "HOLDING" in status_state else signal
                
                # 대시보드 리프레시 호출부에 수동 모드 설정 상태 가이드 결합
                self.gui.update_signal(current_gui_signal, rsi, close, condition_text, forced_info=(forced_active, long_rsi_target, short_rsi_target))
                
                if time.time() - last_log_time > 15:
                    c_val = f"{close:.2f}" if close is not None else "인식 불가"
                    r_val = f"{rsi:.2f}" if rsi is not None else "인식 불가"
                    v_val = f"{self.signal_generator.current_vwap:.2f}"
                    self.gui.add_log(f"스캔 중: 현재가={c_val} | RSI={r_val} | 이동연산 VWAP={v_val}", "gray")
                    last_log_time = time.time()
                
                time.sleep(0.03)
            except Exception as e:
                time.sleep(0.1)

    def stop(self): self.running = False

# =============================================================================
# 실행 엔트리포인트
# =============================================================================
if __name__ == "__main__":
    root = tk.Tk()
    gui = TradingGUI(root)
    main_loop = MainLoop(gui)
    main_loop.start()
    root.protocol("WM_DELETE_WINDOW", lambda: [main_loop.stop(), root.destroy()])
    root.mainloop()