# -*- coding: utf-8 -*-
"""
==================================================
  AOEサバイバル ～ The Last Stand ～
  FF14スタイルボス戦AOE回避ゲーム

  操作方法:
    WASD / 矢印キー : 移動
    Space           : ダッシュ回避 (無敵フレームあり)
    R               : リスタート (ゲームオーバー/クリア時)
    ESC             : 終了

  目標: 3分間ボスのAOEを避け続けろ！
  ライフ5本。ダッシュで無敵回避も活用しよう。
==================================================
  必要ライブラリ:
    pip install pygame
==================================================
"""
import asyncio
import pygame
import math
import random
import sys

# ─────────────────────────────────────────────────
#  基本設定
# ─────────────────────────────────────────────────
SW, SH = 960, 720          # 画面サイズ
FPS    = 60

# アリーナ領域
AX, AY, AW, AH = 70, 100, 820, 510
ACX = AX + AW // 2         # 480
ACY = AY + AH // 2         # 355

GAME_TIME    = 180          # 生存目標秒数
PLAYER_SPEED = 240          # px/sec
PLAYER_R     = 13           # 当たり判定半径
MAX_LIVES    = 5
INV_TIME     = 1.8          # 被弾後無敵時間(秒)
DASH_SPEED   = 560          # ダッシュ速度
DASH_DUR     = 0.22         # ダッシュ持続時間(秒)
DASH_CD      = 1.2          # ダッシュクールダウン(秒)
WARN_ALPHA   = 115          # 警告表示の透明度
DANGER_ALPHA = 200          # 危険ゾーンの透明度

# ─────────────────────────────────────────────────
#  カラー定義
# ─────────────────────────────────────────────────
WHITE      = (255, 255, 255)
BLACK      = (  0,   0,   0)
RED        = (230,  55,  55)
DARK_RED   = (160,  20,  20)
BLUE       = ( 60, 120, 230)
GREEN      = ( 60, 210,  75)
YELLOW     = (255, 225,  55)
ORANGE     = (255, 145,  25)
PURPLE     = (175,  55, 225)
CYAN       = ( 55, 225, 225)
MAGENTA    = (225,  55, 175)
GOLD       = (255, 215,   0)
GRAY       = (120, 120, 120)
LT_GRAY    = (200, 200, 200)
ARENA_BG   = ( 16,  16,  42)
ARENA_GRID = ( 30,  30,  65)
ARENA_BORD = ( 80,  80, 160)
HUD_BG     = ( 10,  10,  28)
BOSS_CLR   = (195,  25,  75)
PLAYER_CLR = ( 75, 175, 255)
WARN_CLR   = (255, 120,  30)
DANGER_CLR = (255,  30,  30)
SAFE_CLR   = ( 30, 255, 100)
LINE_WARN  = (255, 200,  30)
LINE_DNGR  = (255, 160,   0)


# ═══════════════════════════════════════════════════
#  AOE 基底クラス
# ═══════════════════════════════════════════════════
class AOE:
    """AOE攻撃の基底クラス。全AOEはこれを継承する。"""

    def __init__(self, warn_time=1.5, active_time=0.8):
        self.warn_time   = warn_time    # 警告表示時間(秒)
        self.active_time = active_time  # 爆発・危険時間(秒)
        self.elapsed     = 0.0
        self.phase       = "warning"    # "warning" → "active" → "done"

    # ---- 状態プロパティ ----
    @property
    def is_done(self):    return self.phase == "done"
    @property
    def is_active(self):  return self.phase == "active"
    @property
    def is_warning(self): return self.phase == "warning"

    def warn_progress(self):
        return min(self.elapsed / max(self.warn_time, 0.001), 1.0)
    def active_progress(self):
        return min(self.elapsed / max(self.active_time, 0.001), 1.0)

    def update(self, dt):
        self.elapsed += dt
        if self.phase == "warning" and self.elapsed >= self.warn_time:
            self.elapsed -= self.warn_time
            self.phase = "active"
        elif self.phase == "active" and self.elapsed >= self.active_time:
            self.phase = "done"

    def hits(self, px, py):
        """プレイヤー座標(px,py)に当たるか判定"""
        return False

    def draw(self, surface):
        if self.is_warning:
            # 半透明のオレンジ（FF14風：(255, 100, 0, 160)）
            tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
            # 塗りつぶし
            self._draw_shape(tmp, (255, 100, 0, 130)) 
            # 境界線（より濃い色で縁取りすることで安地を明確にする）
            self._draw_shape(tmp, (255, 50, 0, 255), width=2) 
            surface.blit(tmp, (0, 0))
            


# ═══════════════════════════════════════════════════
#  AOE サブクラス群
# ═══════════════════════════════════════════════════

class CircleAOE(AOE):
    """円形爆発AOE ── 最も基本的なパターン"""

    def __init__(self, cx, cy, radius, warn_time=1.5, active_time=0.6):
        super().__init__(warn_time, active_time)
        self.cx, self.cy = cx, cy
        self.radius = radius

    def hits(self, px, py):
        if not self.is_active: return False
        return math.hypot(px - self.cx, py - self.cy) < self.radius - PLAYER_R * 0.5

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        cx, cy, r = int(self.cx), int(self.cy), int(self.radius)
        if self.is_warning:
            prog = self.warn_progress()
            # 点滅しながら縮む残り時間リング
            flicker = int(WARN_ALPHA * (0.5 + 0.5 * math.sin(prog * math.pi * 7)))
            pygame.draw.circle(tmp, (*WARN_CLR, flicker), (cx, cy), r)
            pygame.draw.circle(tmp, (*WARN_CLR, 220), (cx, cy), r, 3)
            # 残り時間インジケーター(収縮する内側リング)
            inner = int(r * (1.0 - prog))
            if inner > 2:
                pygame.draw.circle(tmp, (*YELLOW, 200), (cx, cy), inner, 2)
        elif self.is_active:
            prog = self.active_progress()
            boom = int(r * (1.0 + 0.25 * math.sin(prog * math.pi)))
            pygame.draw.circle(tmp, (*DANGER_CLR, DANGER_ALPHA), (cx, cy), boom)
            pygame.draw.circle(tmp, (255, 220, 80, 220), (cx, cy), int(boom * 0.55))
        surf.blit(tmp, (0, 0))


class LineAOE(AOE):
    """直線レーザーAOE  orientation='H'(水平) / 'V'(垂直)"""

    def __init__(self, pos, orientation, width=55, warn_time=2.0, active_time=0.55):
        super().__init__(warn_time, active_time)
        self.pos = pos                  # H: y座標 / V: x座標
        self.orientation = orientation  # 'H' or 'V'
        self.width = width

    def _rect(self):
        if self.orientation == 'H':
            return pygame.Rect(AX, int(self.pos - self.width // 2), AW, self.width)
        return pygame.Rect(int(self.pos - self.width // 2), AY, self.width, AH)

    def hits(self, px, py):
        if not self.is_active: return False
        if self.orientation == 'H':
            return abs(py - self.pos) < self.width / 2 + PLAYER_R
        return abs(px - self.pos) < self.width / 2 + PLAYER_R

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        r = self._rect()
        if self.is_warning:
            prog = self.warn_progress()
            alpha = int(95 * (0.3 + 0.7 * abs(math.sin(prog * math.pi * 5))))
            pygame.draw.rect(tmp, (*LINE_WARN, alpha), r)
            pygame.draw.rect(tmp, (*LINE_WARN, 220), r, 2)
        elif self.is_active:
            pygame.draw.rect(tmp, (*LINE_DNGR, DANGER_ALPHA), r)
            # コアライン(明るい中心)
            if self.orientation == 'H':
                cr = pygame.Rect(AX, int(self.pos - 5), AW, 10)
            else:
                cr = pygame.Rect(int(self.pos - 5), AY, 10, AH)
            pygame.draw.rect(tmp, (255, 230, 120, 240), cr)
        surf.blit(tmp, (0, 0))


class DonutAOE(AOE):
    """
    ドーナツ型AOE
      inner_safe=True  → 内側が安全、リング部分(外側)が危険
      inner_safe=False → 外側が安全、リング内と中心が危険 (「フィールド中央へ！」)
    """

    def __init__(self, cx, cy, inner_r, outer_r, inner_safe=True,
                 warn_time=2.5, active_time=1.8):
        super().__init__(warn_time, active_time)
        self.cx, self.cy = cx, cy
        self.inner_r  = inner_r
        self.outer_r  = outer_r
        self.inner_safe = inner_safe

    def hits(self, px, py):
        if not self.is_active: return False
        d = math.hypot(px - self.cx, py - self.cy)
        if self.inner_safe:
            # 危険: inner_r < d < outer_r
            return d > self.inner_r - PLAYER_R * 0.5 and d < self.outer_r + PLAYER_R * 0.5
        else:
            # 危険: d < inner_r  または d > outer_r
            return d < self.inner_r + PLAYER_R * 0.5 or d > self.outer_r - PLAYER_R * 0.5

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        cx, cy  = int(self.cx), int(self.cy)
        ir, oro = int(self.inner_r), int(self.outer_r)
        prog = self.warn_progress() if self.is_warning else 1.0
        alpha = int(90 * (0.4 + 0.6 * abs(math.sin(prog * math.pi * 4)))) if self.is_warning else DANGER_ALPHA
        col = WARN_CLR if self.is_warning else DANGER_CLR

        if self.inner_safe:
            # リング部分(危険)を描く: 外円塗りつぶし → 内円をクリア
            pygame.draw.circle(tmp, (*col, alpha), (cx, cy), oro)
            pygame.draw.circle(tmp, (0, 0, 0, 0), (cx, cy), ir)
            pygame.draw.circle(tmp, (*col, 230), (cx, cy), oro, 3)
            pygame.draw.circle(tmp, (*SAFE_CLR, 200), (cx, cy), ir, 3)
        else:
            # 中心部分(危険) + 外側(危険)
            # 外側
            pygame.draw.rect(tmp, (*col, alpha), (AX, AY, AW, AH))
            pygame.draw.circle(tmp, (0, 0, 0, 0), (cx, cy), oro)
            # 中心の危険ゾーン
            pygame.draw.circle(tmp, (*col, alpha), (cx, cy), ir)
            pygame.draw.circle(tmp, (*SAFE_CLR, 200), (cx, cy), oro, 3)
            pygame.draw.circle(tmp, (*col, 230), (cx, cy), ir, 3)

        surf.blit(tmp, (0, 0))


class ConeAOE(AOE):
    """扇形(コーン)AOE ── ボスが特定方向へ放つ扇状の攻撃"""

    def __init__(self, cx, cy, angle_deg, arc_deg, length,
                 warn_time=2.0, active_time=0.7):
        super().__init__(warn_time, active_time)
        self.cx, self.cy = cx, cy
        self.angle  = math.radians(angle_deg)
        self.arc    = math.radians(arc_deg)
        self.length = length

    def hits(self, px, py):
        if not self.is_active: return False
        dx, dy = px - self.cx, py - self.cy
        d = math.hypot(dx, dy)
        if d > self.length + PLAYER_R: return False
        ang  = math.atan2(dy, dx)
        diff = (ang - self.angle + math.pi) % (2 * math.pi) - math.pi
        threshold = self.arc / 2 + math.asin(min(PLAYER_R / max(d, 1), 1.0))
        return abs(diff) < threshold

    def _poly(self, r_mult=1.0):
        pts = [(int(self.cx), int(self.cy))]
        for i in range(21):
            a = self.angle - self.arc / 2 + self.arc * i / 20
            x = self.cx + math.cos(a) * self.length * r_mult
            y = self.cy + math.sin(a) * self.length * r_mult
            pts.append((int(x), int(y)))
        return pts

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        if self.is_warning:
            prog = self.warn_progress()
            alpha = int(90 * (0.3 + 0.7 * abs(math.sin(prog * math.pi * 5))))
            pts = self._poly()
            if len(pts) >= 3:
                pygame.draw.polygon(tmp, (*WARN_CLR, alpha), pts)
                pygame.draw.polygon(tmp, (*WARN_CLR, 210), pts, 3)
        elif self.is_active:
            pts = self._poly()
            if len(pts) >= 3:
                pygame.draw.polygon(tmp, (*DANGER_CLR, DANGER_ALPHA), pts)
            inner = self._poly(0.5)
            if len(inner) >= 3:
                pygame.draw.polygon(tmp, (255, 200, 80, 200), inner)
        surf.blit(tmp, (0, 0))


class SequentialAOE(AOE):
    """
    番号付き逐次爆発AOE ── 1→2→3の順番で爆発
    予告時間中に番号が表示される。順番を把握して避けよ！
    """

    def __init__(self, circles, warn_time=3.0, each_active=0.55, delay=0.45):
        """circles: [(cx, cy, r), ...]"""
        total_active = len(circles) * delay + each_active
        super().__init__(warn_time=warn_time, active_time=total_active)
        self.circles     = circles
        self.delay       = delay
        self.each_active = each_active
        self.font        = None  # Game から注入

    def hits(self, px, py):
        if not self.is_active: return False
        t = self.elapsed
        for i, (cx, cy, r) in enumerate(self.circles):
            bs = i * self.delay
            be = bs + self.each_active
            if bs <= t <= be:
                if math.hypot(px - cx, py - cy) < r - PLAYER_R * 0.5:
                    return True
        return False

    def _exploding(self, i):
        if not self.is_active: return False
        t = self.elapsed
        return i * self.delay <= t <= i * self.delay + self.each_active

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        for i, (cx, cy, r) in enumerate(self.circles):
            cx_i, cy_i, r_i = int(cx), int(cy), int(r)
            if self.is_warning:
                prog  = self.warn_progress()
                alpha = int(80 * (0.3 + 0.7 * abs(math.sin(prog * math.pi * 4))))
                pygame.draw.circle(tmp, (*WARN_CLR, alpha), (cx_i, cy_i), r_i)
                pygame.draw.circle(tmp, (*WARN_CLR, 210), (cx_i, cy_i), r_i, 3)
            elif self.is_active:
                if self._exploding(i):
                    pygame.draw.circle(tmp, (*DANGER_CLR, DANGER_ALPHA), (cx_i, cy_i), r_i)
                    pygame.draw.circle(tmp, (255, 200, 80, 210), (cx_i, cy_i), r_i // 2)
                elif self.elapsed < i * self.delay:
                    pygame.draw.circle(tmp, (*WARN_CLR, 100), (cx_i, cy_i), r_i, 2)
        surf.blit(tmp, (0, 0))
        # 番号表示
        if self.font:
            for i, (cx, cy, r) in enumerate(self.circles):
                if self.is_warning or (self.is_active and not self._exploding(i)
                                       and self.elapsed < i * self.delay):
                    ns = self.font.render(str(i + 1), True, YELLOW)
                    surf.blit(ns, (int(cx) - ns.get_width() // 2,
                                   int(cy) - ns.get_height() // 2))


class RotatingBeamAOE(AOE):
    """
    回転ビームAOE ── ボス中心から複数のビームが回転する
    時計回り/反時計回りをランダムで切り替え
    """

    def __init__(self, cx, cy, start_deg, rot_speed_deg, num_beams,
                 beam_half_w, length, duration=4.5):
        super().__init__(warn_time=1.2, active_time=duration)
        self.cx, self.cy = cx, cy
        self.angle       = math.radians(start_deg)
        self.rot_speed   = math.radians(rot_speed_deg)
        self.num_beams   = num_beams
        self.beam_hw     = beam_half_w  # ビームの半幅
        self.length      = length

    def update(self, dt):
        super().update(dt)
        if self.is_active:
            self.angle += self.rot_speed * dt

    def _polys(self, lm=1.0):
        polys = []
        for i in range(self.num_beams):
            a = self.angle + 2 * math.pi * i / self.num_beams
            p = a + math.pi / 2
            L, W = self.length * lm, self.beam_hw
            cx, cy = self.cx, self.cy
            pts = [
                (cx + math.cos(p) * W,                                  cy + math.sin(p) * W),
                (cx + math.cos(a) * L + math.cos(p) * W,                cy + math.sin(a) * L + math.sin(p) * W),
                (cx + math.cos(a) * L - math.cos(p) * W,                cy + math.sin(a) * L - math.sin(p) * W),
                (cx - math.cos(p) * W,                                  cy - math.sin(p) * W),
            ]
            polys.append([(int(x), int(y)) for x, y in pts])
        return polys

    def hits(self, px, py):
        if not self.is_active: return False
        for i in range(self.num_beams):
            a    = self.angle + 2 * math.pi * i / self.num_beams
            dx, dy = px - self.cx, py - self.cy
            fwd  =  dx * math.cos(a) + dy * math.sin(a)
            side = -dx * math.sin(a) + dy * math.cos(a)
            if 0 <= fwd <= self.length and abs(side) < self.beam_hw + PLAYER_R:
                return True
        return False

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        if self.is_warning:
            for poly in self._polys():
                if len(poly) >= 3:
                    pygame.draw.polygon(tmp, (*LINE_WARN, 60), poly)
                    pygame.draw.polygon(tmp, (*LINE_WARN, 190), poly, 2)
        elif self.is_active:
            for poly in self._polys():
                if len(poly) >= 3:
                    pygame.draw.polygon(tmp, (*DANGER_CLR, 210), poly)
            for poly in self._polys(0.93):
                if len(poly) >= 3:
                    pygame.draw.polygon(tmp, (255, 200, 80, 170), poly)
        surf.blit(tmp, (0, 0))


class CrossAOE(AOE):
    """
    十字型 / X字型AOE
      is_x=False → + 字型  (上下左右が危険、四隅が安全)
      is_x=True  → × 字型  (斜め方向が危険、縦横が安全)
    """

    def __init__(self, cx, cy, size, width, is_x=False,
                 warn_time=2.0, active_time=0.8):
        super().__init__(warn_time, active_time)
        self.cx, self.cy = cx, cy
        self.size  = size
        self.width = width
        self.is_x  = is_x

    def hits(self, px, py):
        if not self.is_active: return False
        dx, dy = px - self.cx, py - self.cy
        W = self.width + PLAYER_R
        if not self.is_x:
            in_range = abs(dx) < self.size and abs(dy) < self.size
            return in_range and (abs(dx) < W or abs(dy) < W)
        else:
            d1 = abs(dx - dy) / math.sqrt(2)
            d2 = abs(dx + dy) / math.sqrt(2)
            in_range = math.hypot(dx, dy) < self.size * 1.42
            return in_range and (d1 < W or d2 < W)

    def _cross_polys(self):
        cx, cy, s, w = int(self.cx), int(self.cy), self.size, self.width
        if not self.is_x:
            return [
                pygame.Rect(cx - w, cy - s, 2 * w, 2 * s),
                pygame.Rect(cx - s, cy - w, 2 * s, 2 * w),
            ], []
        else:
            polys = []
            for deg in (45, -45):
                a    = math.radians(deg)
                perp = a + math.pi / 2
                diag = s * 1.42
                hw   = w
                pts  = [
                    (cx - math.cos(a) * diag + math.cos(perp) * hw,
                     cy - math.sin(a) * diag + math.sin(perp) * hw),
                    (cx + math.cos(a) * diag + math.cos(perp) * hw,
                     cy + math.sin(a) * diag + math.sin(perp) * hw),
                    (cx + math.cos(a) * diag - math.cos(perp) * hw,
                     cy + math.sin(a) * diag - math.sin(perp) * hw),
                    (cx - math.cos(a) * diag - math.cos(perp) * hw,
                     cy - math.sin(a) * diag - math.sin(perp) * hw),
                ]
                polys.append([(int(x), int(y)) for x, y in pts])
            return [], polys

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        col   = WARN_CLR if self.is_warning else DANGER_CLR
        alpha = WARN_ALPHA if self.is_warning else DANGER_ALPHA
        if self.is_warning:
            prog  = self.warn_progress()
            alpha = int(90 * (0.4 + 0.6 * abs(math.sin(prog * math.pi * 5))))
        rects, polys = self._cross_polys()
        for r in rects:
            pygame.draw.rect(tmp, (*col, alpha), r)
            pygame.draw.rect(tmp, (*col, 220), r, 2)
        for p in polys:
            if len(p) >= 3:
                pygame.draw.polygon(tmp, (*col, alpha), p)
                pygame.draw.polygon(tmp, (*col, 220), p, 2)
        surf.blit(tmp, (0, 0))


class CheckerboardAOE(AOE):
    """市松模様AOE ── 交互に危険/安全が入れ替わる"""

    def __init__(self, tile_size=90, offset=0, warn_time=2.2, active_time=2.0):
        super().__init__(warn_time, active_time)
        self.ts     = tile_size
        self.offset = offset  # 0 or 1

    def hits(self, px, py):
        if not self.is_active: return False
        tx = int((px - AX) // self.ts)
        ty = int((py - AY) // self.ts)
        return (tx + ty + self.offset) % 2 == 0

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        col = WARN_CLR if self.is_warning else DANGER_CLR
        if self.is_warning:
            prog  = self.warn_progress()
            alpha = int(85 * (0.4 + 0.6 * abs(math.sin(prog * math.pi * 4))))
        else:
            alpha = DANGER_ALPHA
        for ty in range(int(AH / self.ts) + 2):
            for tx in range(int(AW / self.ts) + 2):
                if (tx + ty + self.offset) % 2 == 0:
                    x = AX + tx * self.ts
                    y = AY + ty * self.ts
                    w = min(self.ts, AX + AW - x)
                    h = min(self.ts, AY + AH - y)
                    if w > 0 and h > 0:
                        r = pygame.Rect(x, y, w, h)
                        pygame.draw.rect(tmp, (*col, alpha), r)
                        if self.is_warning:
                            pygame.draw.rect(tmp, (*col, 200), r, 2)
        surf.blit(tmp, (0, 0))


class WallAOE(AOE):
    """
    壁押しAOE ── フィールドの一方が危険になる
    direction: 'L','R','T','B','LR','TB'
    """

    SAFE_W = 130  # 安全ゾーン幅

    def __init__(self, direction, warn_time=2.5, active_time=1.6):
        super().__init__(warn_time, active_time)
        self.direction = direction

    def hits(self, px, py):
        if not self.is_active: return False
        sw = self.SAFE_W
        d  = self.direction
        if   d == 'L':  return px < AX + AW - sw
        elif d == 'R':  return px > AX + sw
        elif d == 'T':  return py < AY + AH - sw
        elif d == 'B':  return py > AY + sw
        elif d == 'LR': return AX + sw < px < AX + AW - sw
        elif d == 'TB': return AY + sw < py < AY + AH - sw
        return False

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        col   = WARN_CLR if self.is_warning else DANGER_CLR
        prog  = self.warn_progress()
        alpha = int(95 * (0.3 + 0.7 * abs(math.sin(prog * math.pi * 4)))) if self.is_warning else DANGER_ALPHA
        sw    = self.SAFE_W
        d     = self.direction

        # 危険区域の描画用関数
        def draw_danger(rect):
            pygame.draw.rect(tmp, (*col, alpha), rect)
            if self.is_warning:
                # 境界線を少し内側に描画して安置を潰さないようにする
                pygame.draw.rect(tmp, (*col, 180), rect, 2)

        # 安置（最優先）の描画用関数
        def draw_safe(rect):
            # 安置は明るい色でハッキリ表示 (FF14の安置マーカー風)
            # 背景色 (少し強めのシアン/緑系)
            pygame.draw.rect(tmp, (0, 255, 200, 80), rect) 
            # 安置の縁取り（白に近い色で光らせる）
            pygame.draw.rect(tmp, (200, 255, 255, 200), rect, 3)

        # 1. まず危険区域を全て描画
        if   d == 'L':  draw_danger(pygame.Rect(AX, AY, AW - sw, AH))
        elif d == 'R':  draw_danger(pygame.Rect(AX + sw, AY, AW - sw, AH))
        elif d == 'T':  draw_danger(pygame.Rect(AX, AY, AW, AH - sw))
        elif d == 'B':  draw_danger(pygame.Rect(AX, AY + sw, AW, AH - sw))
        elif d == 'LR': draw_danger(pygame.Rect(AX + sw, AY, AW - sw * 2, AH))
        elif d == 'TB': draw_danger(pygame.Rect(AX, AY + sw, AW, AH - sw * 2))

        # 2. 次に安置を「最前面」に上書き描画
        if   d == 'L':  draw_safe(pygame.Rect(AX + AW - sw, AY, sw, AH))
        elif d == 'R':  draw_safe(pygame.Rect(AX, AY, sw, AH))
        elif d == 'T':  draw_safe(pygame.Rect(AX, AY + AH - sw, AW, sw))
        elif d == 'B':  draw_safe(pygame.Rect(AX, AY, AW, sw))
        elif d == 'LR':
            draw_safe(pygame.Rect(AX, AY, sw, AH))
            draw_safe(pygame.Rect(AX + AW - sw, AY, sw, AH))
        elif d == 'TB':
            draw_safe(pygame.Rect(AX, AY, AW, sw))
            draw_safe(pygame.Rect(AX, AY + AH - sw, AW, sw))

        surf.blit(tmp, (0, 0))


class SpreadMarkAOE(AOE):
    """
    スプレッドマーク ── プレイヤーの位置にマーキングして爆発
    warn_time が終わった時点のプレイヤー位置で爆発
    """

    def __init__(self, get_player_pos, radius=70, warn_time=1.2, active_time=0.6):
        super().__init__(warn_time, active_time)
        self._get_pos = get_player_pos
        self.radius   = radius
        self.locked   = False
        self.lx = self.ly = 0

    def update(self, dt):
        if self.is_warning and not self.locked:
            self.lx, self.ly = self._get_pos()
            if self.warn_progress() > 0.85:
                self.locked = True
        super().update(dt)

    def hits(self, px, py):
        if not self.is_active: return False
        return math.hypot(px - self.lx, py - self.ly) < self.radius - PLAYER_R * 0.5

    def draw(self, surf):
        tmp = pygame.Surface((SW, SH), pygame.SRCALPHA)
        cx, cy, r = int(self.lx), int(self.ly), int(self.radius)
        
        if self.is_warning:
            prog = self.warn_progress()
            
            # --- 【改善】進行度に応じて色を変える ---
            if self.locked:
                main_col = (255, 255, 255)  # 位置確定後は白く光る
            elif prog > 0.6:
                main_col = (255, 100, 0)    # 終盤はオレンジ
            else:
                main_col = MAGENTA          # 序盤はマゼンタ
            
            # ターゲットサークル
            pygame.draw.circle(tmp, (*main_col, 180), (cx, cy), r, 3)
            # 十字線の描画
            pygame.draw.line(tmp, (*main_col, 180), (cx - r, cy), (cx + r, cy), 2)
            pygame.draw.line(tmp, (*main_col, 180), (cx, cy - r), (cx, cy + r), 2)

            # --- 【改善】収縮する円をより太く、目立たせる ---
            shrink = int(r * (1.0 - prog))
            if shrink > 2:
                # 爆発直前は黄色から赤へ
                s_col = (255, 255, 0) if prog < 0.8 else (255, 0, 0)
                pygame.draw.circle(tmp, (*s_col, 220), (cx, cy), shrink, 4) # 太さを4に
        surf.blit(tmp, (0, 0))


# ═══════════════════════════════════════════════════
#  プレイヤークラス
# ═══════════════════════════════════════════════════
class Player:
    def __init__(self):
        self.x       = float(ACX)
        self.y       = float(ACY)
        self.lives   = MAX_LIVES
        self.inv_t   = 0.0      # 無敵時間残り
        self.dash_t  = 0.0      # ダッシュ残り時間
        self.dash_cd = 0.0      # ダッシュクールダウン残り
        self.dash_dx = 0.0
        self.dash_dy = 0.0
        self.hit_flash = 0.0    # 被弾フラッシュエフェクト時間

    @property
    def is_invincible(self):
        return self.inv_t > 0 or self.dash_t > 0

    def get_pos(self):
        return (self.x, self.y)

    def update(self, dt, keys):
        # ── ダッシュ入力 ──
        if (keys[pygame.K_SPACE] or keys[pygame.K_LSHIFT]) and self.dash_cd <= 0 and self.dash_t <= 0:
            dx = dy = 0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:  dx -= 1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]: dx += 1
            if keys[pygame.K_w] or keys[pygame.K_UP]:    dy -= 1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:  dy += 1
            if dx == 0 and dy == 0: dx = 1  # デフォルト方向
            mag = math.hypot(dx, dy)
            self.dash_dx = dx / mag
            self.dash_dy = dy / mag
            self.dash_t  = DASH_DUR
            self.dash_cd = DASH_CD

        # ── 移動 ──
        if self.dash_t > 0:
            spd = DASH_SPEED
            self.x += self.dash_dx * spd * dt
            self.y += self.dash_dy * spd * dt
            self.dash_t  -= dt
        else:
            dx = dy = 0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:  dx -= 1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]: dx += 1
            if keys[pygame.K_w] or keys[pygame.K_UP]:    dy -= 1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:  dy += 1
            if dx != 0 or dy != 0:
                mag = math.hypot(dx, dy)
                self.x += dx / mag * PLAYER_SPEED * dt
                self.y += dy / mag * PLAYER_SPEED * dt

        # ── アリーナ内に制限 ──
        self.x = max(AX + PLAYER_R, min(AX + AW - PLAYER_R, self.x))
        self.y = max(AY + PLAYER_R, min(AY + AH - PLAYER_R, self.y))

        # ── クールダウン更新 ──
        if self.dash_cd > 0:    self.dash_cd -= dt
        if self.inv_t   > 0:    self.inv_t   -= dt
        if self.hit_flash > 0:  self.hit_flash -= dt

    def take_hit(self):
        if self.is_invincible: return False
        self.lives    -= 1
        self.inv_t     = INV_TIME
        self.hit_flash = 0.4
        return True

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        # 無敵中は点滅
        if self.is_invincible:
            t = pygame.time.get_ticks() / 1000.0
            if int(t * 8) % 2 == 0 and self.inv_t > 0: return  # 点滅
        # 外周グロー
        glow_surf = pygame.Surface((SW, SH), pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (*PLAYER_CLR, 40), (cx, cy), PLAYER_R + 6)
        surf.blit(glow_surf, (0, 0))
        # 本体
        pygame.draw.circle(surf, WHITE, (cx, cy), 4) # 外枠
        pygame.draw.circle(surf, (255, 0, 0), (cx, cy), 2) # 中心点（判定の核）
        # ダッシュ中は軌跡
        if self.dash_t > 0:
            trail = pygame.Surface((SW, SH), pygame.SRCALPHA)
            for i in range(1, 5):
                tx = cx - int(self.dash_dx * i * 8)
                ty = cy - int(self.dash_dy * i * 8)
                pygame.draw.circle(trail, (*CYAN, 80 - i * 15), (tx, ty), PLAYER_R - i * 2)
            surf.blit(trail, (0, 0))


# ═══════════════════════════════════════════════════
#  ボスクラス
# ═══════════════════════════════════════════════════
class Boss:
    """
    AOEパターンを時間に合わせて発動するボスキャラ
    フェーズごとに使えるアビリティが増え難易度が上がる
    """
    
    
    # ── アビリティ名定義 ──
    ABILITIES_PHASE = [
        # Phase 1 (0-30s)
        ["rain_bombs", "laser_h", "laser_v"],
        # Phase 2 (30-60s)
        ["rain_bombs", "laser_h", "laser_v", "laser_cross", "donut_in", "donut_out"],
        # Phase 3 (60-90s)
        ["rain_bombs", "laser_cross", "rotate_beam", "donut_in", "donut_out", "cone_sweep"],
        # Phase 4 (90-120s)
        ["rain_bombs", "laser_cross", "rotate_beam", "cross_plus", "cross_x", "checkerboard", "wall_slam"],
        # Phase 5 (120-150s)
        ["sequential", "spread_mark", "checkerboard", "wall_slam", "laser_cross", "cross_x"],
        # Phase 6 / Enrage (150-180s)
        ["rain_bombs", "laser_cross", "sequential", "spread_mark",
         "cross_plus", "cross_x", "checkerboard", "wall_slam", "donut_in", "cone_sweep"],
    ]

    # フェーズごとの発動インターバル(秒)
    INTERVALS = [4.0, 3.6, 3.2, 2.7, 2.3, 1.9]

    def __init__(self, get_player_pos):
        self.x, self.y     = ACX, ACY - 30
        self._get_ppos     = get_player_pos
        self.cast_timer    = 0.0
        self.cast_name     = ""
        self.cast_total    = 2.0
        self.cast_elapsed  = 0.0
        self.pending_aoes  = []
        self.anim_t        = 0.0
        self.phase         = 0
        # 各ギミックの最終発動時間を記録
        self.last_used = {} 
        # ギミックごとのクールタイム設定 (秒)
        self.COOLDOWNS = {
            "rotate_beam": 13.0,  # 強力な技は長めに
            "wall_slam": 10.5,
            "checkerboard": 13.0,
            "rain_bombs": 2.5,     # 基本技は短めに
            "spread_mark": 9.5
            # 設定がないものはデフォルト値を使用
        }
    def _phase_for(self, elapsed):
        if elapsed < 30:   return 0
        if elapsed < 60:   return 1
        if elapsed < 90:   return 2
        if elapsed < 120:  return 3
        if elapsed < 150:  return 4
        return 5

    def update(self, dt, game_elapsed):
        self.anim_t += dt
        self.phase = self._phase_for(game_elapsed)
        
        # --- 修正箇所: interval を定義 ---
        interval = self.INTERVALS[self.phase]

        self.cast_timer += dt
        if self.cast_timer >= interval:
            self.cast_timer = 0.0
            
            # 難易度上昇：フェーズに応じて同時発動数を増やす
            num_attacks = 1
            if self.phase >= 3: num_attacks = 2  # フェーズ4 (90s〜)
            if self.phase >= 5: num_attacks = 2  # フェーズ6 (150s〜)
            
            for _ in range(num_attacks):
                self._fire_ability()

    def _fire_ability(self):
        # 1. 【プランナー視点】現在のフェーズで利用可能な全アビリティを取得
        available_pool = self.ABILITIES_PHASE[self.phase]
        
        # 2. 【SE視点】クールタイム（再使用待機時間）が終わっているものだけを抽出
        valid_choices = []
        for ab in available_pool:
            last_time = self.last_used.get(ab, -999.0)
            # 各ギミックのCD設定（無ければデフォルト5.0秒）
            # self.COOLDOWNS は __init__ で定義しておくことを推奨
            cooldown = self.COOLDOWNS.get(ab, 5.0) 
            
            if self.anim_t - last_time >= cooldown:
                valid_choices.append(ab)
        
        # 3. 抽選：有効な選択肢がなければプール全体から、あれば有効なものから選ぶ
        ability = random.choice(valid_choices if valid_choices else available_pool)

        # 4. 発動記録の更新
        self.last_used[ability] = self.anim_t
        self.cast_name = ability
        self.cast_elapsed = 0.0
        px, py = self._get_ppos()

        # 5. 【デバッガー視点】各アビリティの生成（if/elif分岐）
        aoes = []
        if   ability == "rain_bombs":  aoes = self._rain_bombs()
        elif ability == "laser_h":      aoes = self._laser_h()
        elif ability == "laser_v":      aoes = self._laser_v()
        elif ability == "laser_cross":  aoes = self._laser_cross()
        elif ability == "donut_in":     aoes = self._donut(True)
        elif ability == "donut_out":    aoes = self._donut(False)
        elif ability == "rotate_beam":  aoes = self._rotate_beam()
        elif ability == "cone_sweep":   aoes = self._cone_sweep(px, py)
        elif ability == "sequential":   aoes = self._sequential()
        elif ability == "spread_mark":  aoes = self._spread_mark()
        elif ability == "cross_plus":   aoes = self._cross(False)
        elif ability == "cross_x":      aoes = self._cross(True)
        elif ability == "checkerboard": aoes = self._checkerboard()
        elif ability == "wall_slam":    aoes = self._wall_slam()

        self.pending_aoes.extend(aoes)

    # ─── アビリティ生成関数 ───────────────────────────

    def _rain_bombs(self):
        """ランダムな位置に5〜8個の円形爆弾を落とす"""
        n    = random.randint(5, 9)
        wt   = random.uniform(0.8, 1.4)
        size = random.randint(55, 85)
        aoes = []
        for _ in range(n):
            cx = random.randint(AX + size, AX + AW - size)
            cy = random.randint(AY + size, AY + AH - size)
            aoes.append(CircleAOE(cx, cy, size, warn_time=wt))
        return aoes

    def _laser_h(self):
        """水平レーザー 1〜2本"""
        n = random.randint(3, 5) # 6本は多すぎるので5本までに調整
        aoes = []
        used = set()
        for _ in range(n):
            # 最大50回試行して見つからなければ次へ
            for _attempt in range(50):
                y = random.randint(AY + 40, AY + AH - 40)
                # 間隔を60pxに緩和
                if all(abs(y - u) > 60 for u in used):
                    used.add(y)
                    aoes.append(LineAOE(y, 'H', width=random.randint(45, 60)))
                    break
        return aoes

    def _laser_v(self):
        """垂直レーザー 1〜2本"""
        n = random.randint(3, 5)
        aoes = []
        used = set()
        for _ in range(n):
            for _attempt in range(50):
                x = random.randint(AX + 40, AX + AW - 40)
                # 垂直方向も間隔を緩和
                if all(abs(x - u) > 80 for u in used):
                    used.add(x)
                    aoes.append(LineAOE(x, 'V', width=random.randint(45, 60)))
                    break
        return aoes

    def _laser_cross(self):
        """中央十字レーザー(H + V)"""
        return [
            LineAOE(ACY, 'H', width=60, warn_time=2.2),
            LineAOE(ACX, 'V', width=60, warn_time=2.2),
        ]

    def _donut(self, inner_safe):
        ir = random.randint(80, 110)
        or_ = random.randint(200, 280)
        return [DonutAOE(ACX, ACY, ir, or_, inner_safe=inner_safe, warn_time=2.8)]

    def _rotate_beam(self):
        num  = random.choice([2, 3, 4])
        spd  = random.choice([30, -40, 50, -60])
        bw   = random.randint(22, 35)
        L    = max(AW, AH)
        dur  = random.uniform(0.3, 0.5)
        return [RotatingBeamAOE(ACX, ACY, random.uniform(0, 360), spd, num, bw, L, duration=dur)]

    def _cone_sweep(self, px, py):
        """プレイヤー方向に扇形攻撃"""
        dx, dy = px - ACX, py - ACY
        base   = math.degrees(math.atan2(dy, dx))
        arc    = random.randint(150, 210)
        L      = max(AW, AH)
        return [ConeAOE(ACX, ACY, base, arc, L, warn_time=2.2)]

    def _sequential(self):
        """番号付き4〜6個の逐次爆発"""
        n    = random.randint(4, 6)
        size = random.randint(65, 95)
        circles = []
        for _ in range(n):
            cx = random.randint(AX + size, AX + AW - size)
            cy = random.randint(AY + size, AY + AH - size)
            circles.append((cx, cy, size))
        aoe = SequentialAOE(circles, warn_time=3.0, each_active=0.5, delay=0.5)
        return [aoe]

    def _spread_mark(self):
        """プレイヤー位置に収束するマーカー爆弾"""
        aoes = []
        n    = random.randint(1, 2)
        for _ in range(n):
            aoes.append(SpreadMarkAOE(self._get_ppos, radius=75, warn_time=2.8))
        return aoes

    def _cross(self, is_x):
        size = min(AW, AH) // 2
        w    = random.randint(55, 90)
        return [CrossAOE(ACX, ACY, size, w, is_x=is_x, warn_time=2.2)]

    def _checkerboard(self):
        tile = random.choice([80, 90, 100])
        offset = random.randint(0, 1)
        return [CheckerboardAOE(tile_size=tile, offset=offset, warn_time=2.0, active_time=2.5)]

    def _wall_slam(self):
        d = random.choice(['L', 'R', 'T', 'B', 'LR', 'TB'])
        return [WallAOE(d, warn_time=3.8)]

    def draw(self, surf, font_sm):
        # ボスの本体
        bx, by = int(self.x), int(self.y)
        t = self.anim_t
        pulse = int(5 * math.sin(t * 3))
        # グロー
        glow = pygame.Surface((SW, SH), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*BOSS_CLR, 30), (bx, by), 50 + pulse)
        surf.blit(glow, (0, 0))
        # 外周
        pygame.draw.circle(surf, DARK_RED, (bx, by), 38 + pulse)
        pygame.draw.circle(surf, BOSS_CLR, (bx, by), 32 + pulse)
        pygame.draw.circle(surf, (255, 80, 100), (bx, by), 32 + pulse, 3)
        # 目
        for ex, ey in [(bx - 10, by - 5), (bx + 10, by - 5)]:
            pygame.draw.circle(surf, YELLOW, (ex, ey), 6)
            pygame.draw.circle(surf, BLACK, (ex, ey), 3)
        # ボス名
        label = font_sm.render("ULTIMA CHAOS", True, (255, 150, 150))
        surf.blit(label, (bx - label.get_width() // 2, by + 45))

    # フェーズ名
    PHASE_NAMES = [
        "フェーズ1 ── 目覚め",
        "フェーズ2 ── 怒り",
        "フェーズ3 ── 嵐の渦",
        "フェーズ4 ── 混沌",
        "フェーズ5 ── 深淵",
        "⚠ ENRAGE ⚠",
    ]
    PHASE_COLORS = [GREEN, CYAN, YELLOW, ORANGE, PURPLE, RED]


# ═══════════════════════════════════════════════════
#  ゲームクラス (メインループ管理)
# ═══════════════════════════════════════════════════
class Game:

    STATE_MENU     = 0
    STATE_PLAYING  = 1
    STATE_DEAD     = 2   # 一時停止(残機あり)
    STATE_GAMEOVER = 3
    STATE_VICTORY  = 4

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SW, SH))
        pygame.display.set_caption("AOEサバイバル ～ The Last Stand ～")
        self.clock  = pygame.time.Clock()

        # フォント読み込み (日本語対応フォントを試みる)
        self._init_fonts()
        self._reset()
        self.state = self.STATE_MENU

    def _init_fonts(self):
        pygame.font.init()
        import sys

        if sys.platform == "emscripten":
            # ── ブラウザ環境：TTFを直接読み込む ──
            bold_path       = "MPLUS1p-Bold.ttf"
            extrabold_path  = "MPLUS1p-ExtraBold.ttf"

            self.font_lg  = pygame.font.Font(extrabold_path, 52)  # タイトル・GAME OVER・CLEAR
            self.font_md  = pygame.font.Font(bold_path, 32)       # サブタイトル
            self.font_sm  = pygame.font.Font(bold_path, 20)       # HUD・操作説明
            self.font_num = pygame.font.Font(bold_path, 26)       # 数値
            self.font_seq = pygame.font.Font(bold_path, 22)       # 番号爆弾
        else:
            # ── デスクトップ環境：従来のシステムフォント検索 ──
            jp_candidates = ["Yu Gothic", "Meiryo", "MS Gothic", "Hiragino Maru Gothic Pro",
                             "TakaoPGothic", "Noto Sans CJK JP", "IPAGothic"]
            jp_font = None
            for f in jp_candidates:
                try:
                    test = pygame.font.SysFont(f, 20)
                    if test: jp_font = f; break
                except Exception:
                    pass
            base = jp_font
            self.font_lg  = pygame.font.SysFont(base, 52, bold=True)
            self.font_md  = pygame.font.SysFont(base, 32, bold=True)
            self.font_sm  = pygame.font.SysFont(base, 20, bold=True)
            self.font_num = pygame.font.SysFont(base, 26, bold=True)
            self.font_seq = pygame.font.SysFont(base, 22, bold=True)

    def _reset(self):
        self.player    = Player()
        self.boss      = Boss(self.player.get_pos)
        self.aoes      = []
        self.elapsed   = 0.0
        self.dead_t    = 0.0  # 死亡演出タイマー

        # SequentialAOE にフォントを注入するため後でセットする
        self._pending_font_inject = True

    async def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            self._handle_events()
            self._update(dt)
            self._draw()
            pygame.display.flip()
            await asyncio.sleep(0)


    # ─── イベント処理 ──────────────────────────────
    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
                if event.key == pygame.K_RETURN or event.key == pygame.K_SPACE:
                    if self.state == self.STATE_MENU:
                        self.state = self.STATE_PLAYING
                if event.key == pygame.K_r:
                    if self.state in (self.STATE_GAMEOVER, self.STATE_VICTORY, self.STATE_DEAD):
                        self._reset()
                        self.state = self.STATE_PLAYING

    # ─── 更新 ──────────────────────────────────────
    def _update(self, dt):
        if self.state == self.STATE_PLAYING:
            self.elapsed += dt
            keys = pygame.key.get_pressed()
            self.player.update(dt, keys)
            self.boss.update(dt, self.elapsed)

            # ボスのAOEキュー処理
            for aoe in self.boss.pending_aoes:
                if isinstance(aoe, SequentialAOE):
                    aoe.font = self.font_seq
                self.aoes.append(aoe)
            self.boss.pending_aoes.clear()

            # AOE更新 & 当たり判定
            for aoe in self.aoes:
                aoe.update(dt)
                if aoe.is_active and not self.player.is_invincible:
                    if aoe.hits(self.player.x, self.player.y):
                        hit = self.player.take_hit()
                        if hit and self.player.lives <= 0:
                            self.state = self.STATE_GAMEOVER
                        elif hit and self.player.lives > 0:
                            self.state = self.STATE_DEAD
                            self.dead_t = 1.2

            # 終了AOE除去
            self.aoes = [a for a in self.aoes if not a.is_done]

            # クリア判定
            if self.elapsed >= GAME_TIME:
                self.state = self.STATE_VICTORY

        elif self.state == self.STATE_DEAD:
            self.dead_t -= dt
            if self.dead_t <= 0:
                self.state = self.STATE_PLAYING

    # ─── 描画 ──────────────────────────────────────
    def _draw(self):
        self.screen.fill(HUD_BG)

        if self.state == self.STATE_MENU:
            self._draw_menu()
        elif self.state in (self.STATE_PLAYING, self.STATE_DEAD):
            self._draw_arena()
            self._draw_aoes()
            self.boss.draw(self.screen, self.font_sm)
            if not (self.state == self.STATE_DEAD and int(pygame.time.get_ticks() / 150) % 2):
                self.player.draw(self.screen)
            self._draw_hud()
            if self.state == self.STATE_DEAD:
                self._draw_overlay("被弾!", RED, sub="Rキーでリスタート / 自動回復中...")
        elif self.state == self.STATE_GAMEOVER:
            self._draw_arena()
            self._draw_aoes()
            self._draw_hud()
            self._draw_overlay("GAME OVER", RED,
                                sub=f"生存時間: {self.elapsed:.1f}秒  [R] リスタート")
        elif self.state == self.STATE_VICTORY:
            self._draw_arena()
            self._draw_hud()
            self._draw_overlay("CLEAR!!", GOLD,
                                sub="3分間生き抜いた！  [R] もう一度")

    def _draw_arena(self):
        # 背景
        pygame.draw.rect(self.screen, ARENA_BG, (AX, AY, AW, AH))
        # グリッド線
        for gx in range(AX, AX + AW, 80):
            pygame.draw.line(self.screen, ARENA_GRID, (gx, AY), (gx, AY + AH))
        for gy in range(AY, AY + AH, 80):
            pygame.draw.line(self.screen, ARENA_GRID, (AX, gy), (AX + AW, gy))
        # 中央十字マーカー
        pygame.draw.line(self.screen, (50, 50, 90), (ACX, AY), (ACX, AY + AH))
        pygame.draw.line(self.screen, (50, 50, 90), (AX, ACY), (AX + AW, ACY))
        # ボーダー
        pygame.draw.rect(self.screen, ARENA_BORD, (AX, AY, AW, AH), 3)

    def _draw_aoes(self):
        for aoe in self.aoes:
            aoe.draw(self.screen)

    def _draw_hud(self):
        # ── 上部HUDバー ──
        hud_rect = pygame.Rect(0, 0, SW, 95)
        pygame.draw.rect(self.screen, HUD_BG, hud_rect)
        pygame.draw.line(self.screen, ARENA_BORD, (0, 94), (SW, 94), 2)

        # タイトル
        title = self.font_sm.render("AOEサバイバル ～ The Last Stand ～", True, (150, 150, 200))
        self.screen.blit(title, (10, 5))

        # 残り時間
        remain = max(0, GAME_TIME - self.elapsed)
        m, s   = int(remain) // 60, int(remain) % 60
        col    = RED if remain < 30 else (ORANGE if remain < 60 else CYAN)
        t_str  = f"{m}:{s:02d}"
        t_surf = self.font_lg.render(t_str, True, col)
        self.screen.blit(t_surf, (SW // 2 - t_surf.get_width() // 2, 8))

        # 時間バー
        bar_w = 300
        bar_x = SW // 2 - bar_w // 2
        bar_y = 65
        pygame.draw.rect(self.screen, DARK_RED, (bar_x, bar_y, bar_w, 12), border_radius=6)
        filled = int(bar_w * remain / GAME_TIME)
        if filled > 0:
            pygame.draw.rect(self.screen, col, (bar_x, bar_y, filled, 12), border_radius=6)
        pygame.draw.rect(self.screen, LT_GRAY, (bar_x, bar_y, bar_w, 12), 1, border_radius=6)

        # ライフ(ハート)
        for i in range(MAX_LIVES):
            c = RED if i < self.player.lives else (60, 30, 30)
            hx = 20 + i * 28
            hy = 35
            pygame.draw.circle(self.screen, c, (hx, hy), 10)
            pygame.draw.circle(self.screen, c, (hx + 10, hy), 10) # noqa
            pts = [(hx - 10, hy + 2), (hx + 20, hy + 2), (hx + 5, hy + 20)]
            pygame.draw.polygon(self.screen, c, pts)
        lives_lbl = self.font_sm.render("LIVES", True, GRAY)
        self.screen.blit(lives_lbl, (20, 20))

        # ダッシュゲージ
        dc_label = self.font_sm.render("DASH", True, CYAN if self.player.dash_cd <= 0 else GRAY)
        self.screen.blit(dc_label, (SW - 120, 20))
        gauge_w = 100
        gauge_x = SW - 120
        gauge_y = 40
        pygame.draw.rect(self.screen, (30, 60, 60), (gauge_x, gauge_y, gauge_w, 12), border_radius=5)
        if self.player.dash_cd <= 0:
            fill_w = gauge_w
        else:
            fill_w = int(gauge_w * (1 - self.player.dash_cd / DASH_CD))
        if fill_w > 0:
            pygame.draw.rect(self.screen, CYAN, (gauge_x, gauge_y, fill_w, 12), border_radius=5)
        pygame.draw.rect(self.screen, CYAN, (gauge_x, gauge_y, gauge_w, 12), 1, border_radius=5)

        # フェーズ表示
        phase = self.boss.phase
        pcol  = Boss.PHASE_COLORS[phase]
        pname = Boss.PHASE_NAMES[phase]
        p_surf = self.font_sm.render(pname, True, pcol)
        self.screen.blit(p_surf, (SW - p_surf.get_width() - 10, 65))

        # ── 操作説明 (下部) ──
        ctrl = self.font_sm.render("移動:WASD/矢印  ダッシュ(無敵):Space  終了:ESC", True, GRAY)
        self.screen.blit(ctrl, (SW // 2 - ctrl.get_width() // 2, SH - 22))

    def _draw_overlay(self, text, color, sub=""):
        overlay = pygame.Surface((SW, SH), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (0, 0, 0, 140), (0, 0, SW, SH))
        self.screen.blit(overlay, (0, 0))
        ts = self.font_lg.render(text, True, color)
        self.screen.blit(ts, (SW // 2 - ts.get_width() // 2, SH // 2 - 60))
        if sub:
            ss = self.font_md.render(sub, True, LT_GRAY)
            self.screen.blit(ss, (SW // 2 - ss.get_width() // 2, SH // 2 + 20))

    def _draw_menu(self):
        # グラデーション背景
        for i in range(SH):
            c = (int(10 + i * 0.04), int(5 + i * 0.02), int(20 + i * 0.05))
            pygame.draw.line(self.screen, c, (0, i), (SW, i))

        # タイトル
        t1 = self.font_lg.render("AOEサバイバル", True, GOLD)
        t2 = self.font_md.render("～ The Last Stand ～", True, (200, 180, 100))
        self.screen.blit(t1, (SW // 2 - t1.get_width() // 2, 160))
        self.screen.blit(t2, (SW // 2 - t2.get_width() // 2, 225))

        # ゲーム説明
        lines = [
            "ボスULTIMA CHAOSの猛攻を3分間耐え抜け！",
            "",
            "◆ 攻撃パターン",
            "  爆弾雨 / レーザー / 回転ビーム / ドーナツ",
            "  扇形コーン / 番号爆弾 / スプレッドマーク",
            "  十字攻撃 / 市松攻撃 / 壁押し 全10種!",
            "",
            "◆ 操作",
            "  WASD / 矢印キー : 移動",
            "  Space           : ダッシュ回避 (無敵フレームあり)",
            "  R               : リスタート",
            "  ESC             : 終了",
            "",
            "◆ 難易度",
            "  時間が経つほど攻撃パターンが増え激化する",
            f"  ライフ: {MAX_LIVES} 本",
        ]
        y = 290
        for line in lines:
            s = self.font_sm.render(line, True, LT_GRAY if not line.startswith("◆") else CYAN)
            self.screen.blit(s, (SW // 2 - s.get_width() // 2, y))
            y += 24

        # スタート
        blink = int(pygame.time.get_ticks() / 500) % 2
        if blink:
            start = self.font_md.render("[ Enter / Space でスタート ]", True, YELLOW)
            self.screen.blit(start, (SW // 2 - start.get_width() // 2, SH - 70))


# ═══════════════════════════════════════════════════
#  エントリーポイント
# ═══════════════════════════════════════════════════
async def main():          # ← async を追加
    game = Game()
    await game.run()       # ← await を追加



asyncio.run(main()) 
