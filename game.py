#!/usr/bin/env python
# coding: utf-8

import pygame
import sys
import os
import random
import time
import json
import glob
from collections import deque
from pygame.locals import *
from game_data import *
from game_text import *
from assets import load_images, load_sounds, load_floor_variants, load_wall_variants, make_wall_top


BATTLE_UI_LAYOUT = {
    "player_panel": {
        "x_offset": 10,
        "top_margin": 20,
        "width": 325,
        "height": 140,
    },
    "status": {
        "x_offset_from_panel": 30,
        "y_gap_from_panel": 10,
        "line_gap": 4,
    },
    "enemy": {
        "name_bottom_offset": 120,
        "bar_y_offset": 30,
        "state_y_offset": 52,
        "label_x_offset": 40,
        "bar_x_offset": 30,
        "bar_width": 200,
        "bar_height": 10,
    },
    "message_window": {
        "width": 300,
        "height": 530,
        "right_margin": 10,
        "top_margin": 50,
        "text_x_margin": 30,
        "text_y_margin": 40,
        "line_height": 48,
    },
}

WEAPON_LEVEL_ATTRS = {"shield": "pl_shield", "armor": "pl_armor", "sword": "pl_sword"}
EQUIP_SLOT_ATTRS = {"shield": "eq_shield", "armor": "eq_armor", "sword": "eq_sword"}
WEAPON_UPGRADE_ITEM_ATTRS = {"sword": "tool_sword_polish", "shield": "tool_shield_harden", "armor": "tool_armor_patch"}
MODE_LABELS = {"normal": "ノーマル", "hard": "ハード"}
TITLE_MAIN_OPTIONS = ["はじめから", "つづきから", "音楽をきく", "ゲーム終了"]
MUSIC_DEFAULT_UNLOCKED = {"bgm_title.mp3", "bgm_battle_0.mp3", "bgm_battle_1.mp3"}
MUSIC_FILE_ORDER = (
    "bgm_title.mp3",
    "bgm_battle_0.mp3",
    "bgm_battle_1.mp3",
    "bgm_battle_2.mp3",
    "bgm_0.mp3",
    "bgm_1.mp3",
    "bgm_2.mp3",
    "bgm_3.mp3",
    "bgm_4.mp3",
    "bgm_5.mp3",
    "bgm_6.mp3",
    "bgm_7.mp3",
    "bgm_8.mp3",
    "bgm_9.mp3",
)
MUSIC_LABELS = {
    "bgm_title.mp3": "タイトル画面",
    "bgm_battle_0.mp3": "通常戦闘",
    "bgm_battle_1.mp3": "通常ボス戦",
    "bgm_battle_2.mp3": "ラスボス戦",
    "bgm_0.mp3": "地下1-10階",
    "bgm_1.mp3": "地下11-20階",
    "bgm_2.mp3": "地下21-30階",
    "bgm_3.mp3": "地下31-40階",
    "bgm_4.mp3": "地下41-50階",
    "bgm_5.mp3": "地下51-60階",
    "bgm_6.mp3": "地下61-70階",
    "bgm_7.mp3": "地下71-80階",
    "bgm_8.mp3": "地下81-90階",
    "bgm_9.mp3": "地下91-100階",
}

ZUKAN_ENEMY_THUMB_SCALE = 0.5
DUNGEON_DEAD_END_BRAID_RATE = 0.85
DIR_UP = "up"
DIR_DOWN = "down"
DIR_LEFT = "left"
DIR_RIGHT = "right"
DIRECTION_KEY_GROUPS = (
    (DIR_UP, (K_UP, K_w)),
    (DIR_DOWN, (K_DOWN, K_s)),
    (DIR_LEFT, (K_LEFT, K_a)),
    (DIR_RIGHT, (K_RIGHT, K_d)),
)
INPUT_POLL_INTERVAL = 0.005


class BufferedKeyState:
    # 現在押下中のキーと前フレーム後に発生したKEYDOWNを同じkey[]形式で参照させる
    def __init__(self, pressed, buffered_keys):
        self.pressed = pressed
        self.buffered_keys = buffered_keys

    def __getitem__(self, key_code):
        return self.pressed[key_code] or key_code in self.buffered_keys


# セーブデータ3枠の到達階と難易度を読み取り、タイトル画面の表示に使う一覧を返す
def load_save_summaries(base_path):
    floorlist = []
    modelist = []
    extralist = []
    for i in range(3):
        with open(base_path + "/savedata/data{}.json".format(i+1), "r") as f:
            loaddata = json.load(f)
            floorlist.append(loaddata["floor"])
            modelist.append(loaddata["mode"])
            extralist.append(loaddata["extra_stage"])
    return floorlist, modelist, extralist


class Game:
    # 画像・音声・プレイヤー状態・進行フラグなどゲーム全体の初期状態を構築する
    def __init__(self):
        self.path = os.path.dirname(os.path.abspath(sys.argv[0]))

        images = load_images(self.path)
        self.imgTitle = images.title
        self.wall_variantsA = images.wallAs
        self.wall_variantsB = images.wallBs
        self.imgWall = self.wall_variantsA[0]
        self.imgWall2 = self.wall_variantsB[0]
        self.wall_item = None
        self.imgBtlBG = images.btl_bg
        self.imgEnemy = images.enemy
        self.imgFloor = images.floors
        self.imgPlayerBase0 = images.players
        self.imgPlayerBase1 = [
            pygame.image.load(self.path + f"/image/mychr/mychr_{i//3}_{i%3}_1.png")
            for i in range(12)
        ]
        self.imgPlayerBase1.append(pygame.image.load(self.path + "/image/mychr/mychr_4_0_1.png"))
        self.imgPlayer = self.imgPlayerBase0
        self.imgEffect = images.effects
        self.imgFairy = pygame.image.load(self.path + "/image/fairy.png")
        self.imgFloorCure = pygame.image.load(self.path + "/image/floor/floor_cure.png")
        self.imgFloorWarp = pygame.image.load(self.path + "/image/floor/floor_warp.png")
        self.imgIbox = pygame.image.load(self.path + "/image/ibox.png")
        self.imgLockedStairs = pygame.image.load(self.path + "/image/locked_stairs.png")
        self.imgWallInfo = pygame.image.load(self.path + "/image/wall_info.png")
        self.wall_check = None
        self.wall_book = None
        self.boss_image_path = ""

        self.floor_variants = load_floor_variants(self.path, 0)
        if not self.floor_variants:
            self.floor_variants = [self.imgFloor[0]]
        self.floor_variants_flipped = [pygame.transform.flip(img, True, False) for img in self.floor_variants]
        self.imgFloor[0] = self.floor_variants[0]

        self.floorlist, self.modelist, self.extralist = load_save_summaries(self.path)

        self.idx = 0
        self.title_mode = 0
        self.title_cmd = 0
        self.music_cmd = 0
        self.music_playing_file = ""
        self.music_entries = self.build_music_entries()
        self.unlocked_music = set()
        self.load_music_unlocks()
        self.difficulty_cmd = 0
        self.tmr = 0
        self.floor = 0
        self.extra_stage = 0
        self.mode = "normal"
        self.boss = 0

        self.pl_x = 0
        self.pl_y = 0
        self.pl_d = 0
        self.pl_a = 2
        self.pl_lifemax = 0
        self.pl_life = 0
        self.pl_str = 0
        self.pl_mag = 0
        self.pl_magmax = 1000
        self.pl_exp = 0
        self.pl_level = 1
        self.pl_shield = [0, 0, 0]
        self.pl_armor = [0, 0, 0]
        self.pl_sword = [0, 0, 0]
        self.eq_shield = 0
        self.eq_armor = 0
        self.eq_sword = 0
        self.potion = 0
        self.potion_lv = 0
        self.blazegem = 0
        self.blazegem_lv = 0
        self.guard = 0
        self.guard_lv = 0
        self.truth_fragment = 0
        self.truth_fragment_floors = set()
        self.truth_fragment_collected_current_floor = False
        self.floor_warp_floors = {1}
        self.heirloom_pendant = 1
        self.empty_can = 0
        self.tool_food = 0
        self.tool_magic_water = 0
        self.tool_magic_seed = 0
        self.tool_growth = 0
        self.tool_sword_polish = 0
        self.tool_shield_harden = 0
        self.tool_armor_patch = 0
        self.tool_warp = 0
        self.treasure = 0

        self.emy_name = ""
        self.emy_lev = 0
        self.emy_lifemax = 0
        self.emy_life = 0
        self.emy_str = 0
        self.emy_x = 0
        self.emy_y = 0
        self.emy_step = 0
        self.emy_blink = 0
        self.emy_typ = 0
        self.death_hint_id = "default"

        self.dmg_eff = 0
        self.menu_cmd = 0
        self.zukan_menu_cmd = 0
        self.zukan_kind = 0
        self.zukan_cursor = 0
        self.zukan_detail = 0
        self.zukan_back_lock = False
        self.zukan_accept_lock = False
        self.zukan_detail_move_lock = False
        self.zukan_enemy_cache = {}
        self.encountered_enemies = set()
        self.wall_book_read_floors = set()
        self.book_cmd = 0
        self.confirm_cmd = 0
        self.load_accept_lock = False
        self.title_confirm_lock = False
        self.save_confirm_lock = False
        self.menu_back_lock = False
        self.menu_accept_lock = False
        self.tool_back_lock = False
        self.tool_accept_lock = False
        self.tool_cmd = 0
        self.tool_confirm_active = False
        self.tool_confirm_cmd = 0
        self.tool_use_count = 1
        self.tool_growth_choice_active = False
        self.tool_growth_choice_cmd = 0
        self.tool_weapon_choice_active = False
        self.tool_weapon_choice_cmd = 0
        self.tool_weapon_choice_targets = []
        self.tool_weapon_choice_tool_id = ""
        self.tool_weapon_choice_prompt = ""
        self.tool_warp_choice_active = False
        self.tool_warp_choice_cmd = 0
        self.tool_notice_text = ""
        self.tool_notice_timer = 0
        self.equip_cursor = 0
        self.equip_back_lock = False
        self.equip_accept_lock = False
        self.settings_cmd = 0
        self.settings_back_lock = False
        self.settings_accept_lock = False
        self.save_cmd = 0
        self.save_from_stair = False
        self.save_from_boss_talk = False
        self.save_from_ending_extra = False
        self.stair_save_slot = 0
        self.stair_choice_cmd = 0
        self.stair_prompted = False
        self.stair_choice_input_lock = False
        self.ending_save_choice_input_lock = False
        self.boss_talk_choice_cmd = 2
        self.boss_talk_choice_input_lock = False
        self.boss_transition_mode = False
        self.floor_transition_delta = 1
        self.btl_cmd = 0
        self.powup = 1
        self.emy_powup = 1
        self.powup_new_this_turn = False
        self.emy_powup_new_this_turn = False
        self.poison = 0
        self.poison_new_this_turn = False
        self.player_frozen_next_turn = False
        self.emy_poison = 0
        self.emy_defence = False
        self.madoka = 0
        self.pl_burn_turns = 0
        self.burn_turns = 0
        self.inferno = 0
        self.boss_mode = "normal"
        self.guard_remain = 0
        self.change = 0
        self.auto_equip_attack_sword = False
        self.auto_equip_magic_staff = False
        self.auto_equip_bomb_cannon = False
        self.auto_equip_guard_shield = False
        self.auto_equip_potion_armor = False
        self.bgm_volume_level = 5
        self.se_volume_level = 5
        self.battle_restore_eq_shield = 0
        self.battle_restore_eq_armor = 0
        self.battle_restore_eq_sword = 0
        self.battle_auto_equip_used = False
        self.wall_item = None
        self.fairy_pos = None
        self.fixed_floor_offset = (0, 0)  # Track offset for padded fixed floors

        self.maze = [[0 for j in range(MAZE_W)] for i in range(MAZE_H)]
        self.dungeon = [[0 for j in range(DUNGEON_W)] for i in range(DUNGEON_H)]

        self.message = [""] * 10
        self.init_floor_variant_map()
        self.init_wall_variant_map()
        self.init_floor_flip_map()
        self.prologue_lines = PROLOGUE_LINES
        self.prologue_input_lock = False
        self.floor_title_active = False
        self.floor_title_pos = None
        self.boss_talk_lines = []
        self.boss_talk_index = 0
        self.boss_talk_kind = "init"
        self.boss_map_cache = {}
        self.bg_cache = {}
        self.last_btl_bg_idx = None
        self.prev_return = False
        self.prev_z = False
        self.direction_input = set()
        self.direction_physical = set()
        self.direction_pending = deque()
        self.direction_active_presses = {}
        self.boss_talk_char_count = 0
        self.boss_talk_last_tick = 0
        self.move_bgm_path = ""
        self.move_bgm_pos_ms = 0
        self.move_bgm_start_time = 0.0
        self.bgm_length_ms_cache = {}
        self.keep_title_bgm_on_next_title = False
        self.recollection_stage = 0
        self.emy_skip_turn = False
        self.item_talk_lines = []
        self.item_talk_index = 0
        self.item_talk_char_count = 0
        self.item_talk_last_tick = 0
        self.tool_desc_tool_id = ""
        self.tool_desc_char_count = 0
        self.tool_desc_last_tick = 0
        self.item_popup_text = ""
        self.enemy_poison_fail_count = 0
        self.enemy_powup_fail_count = 0
        self.item_event_phase = 0
        self.item_choice = 0
        self.item_reward = None
        self.item_event_kind = ""
        self.item_reward_count = 3
        self.item_event_popup_timer = 0
        self.true_episode_heard = False
        self.wall_item = None
        self.event_wall_pos = None
        self.event_talk_lines = []
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = 0
        self.event_talk_return_idx = 100
        self.event_talk_return_tmr = 0
        self.wall_event = None
        self.truth_fragment_drop_battle = False
        self.growth_essence_drop_battle = False
        self.map_seen = None
        self.map_stairs = None
        self.map_bosses = None
        self.map_item_walls = None
        self.map_event_walls = None
        self.map_info_walls = None
        self.map_check_walls = None
        self.map_book_walls = None
        self.map_cocoons = None
        self.map_tboxes = None
        self.map_wboxes = None
        self.map_cure_floors = None
        self.map_floor_warps = None
        self.map_iboxes = None
        self.map_grid_surface = None
        self.map_surface = None
        self.map_surface_scale = None
        self.map_surface_size = None
        self.fixed_floor_data = None
        self.last_talk_mode = 1
        self.floor_transition_target = None
        self.show_thanks_after_recollection = False
        self.reset_tutorial_runtime()

    # フロアごとの床タイル差し替え結果を保持する辞書を初期化する
    def init_floor_variant_map(self):
        count = max(len(self.floor_variants), 1)
        self.floor_var_map = [[random.randint(0, count - 1) for j in range(DUNGEON_W)] for i in range(DUNGEON_H)]

    # 通常壁の差し替え結果を保持し、wall*_0を8割、wall*_1を2割で使う
    def init_wall_variant_map(self):
        count = len(self.wall_variantsA)
        if count <=1:
            self.wall_var_map =[[0 for j in range (DUNGEON_W )]for i in range (DUNGEON_H )]
        else:
            self.wall_var_map =[[1 if random .random ()<0.08 else 0 for j in range (DUNGEON_W )]for i in range (DUNGEON_H )]

    # 床タイルの左右反転パターンを保持する辞書を初期化する
    def init_floor_flip_map(self):
        self.floor_flip_map = [[random.randint(0, 1) for j in range(DUNGEON_W)] for i in range(DUNGEON_H)]

    # 現フレームの方向キー/WSAD入力を押下瞬間と長押しリピートに分けて更新する
    def update_direction_input(self, key):
        physical_dirs = self.get_directions_from_pressed(key)
        self.direction_input = set()
        self.direction_physical = physical_dirs
        if self.direction_pending:
            press = self.direction_pending.popleft()
            self.direction_input.add(press["direction"])
            # 同時に押されている別方向も同じ更新で処理し、斜め移動を維持する。
            if self.direction_active_presses.get(press["key_code"]) == press["press_id"]:
                self.direction_input.update(physical_dirs)
                self.direction_pending = deque(
                    pending for pending in self.direction_pending
                    if not (pending["direction"] != press["direction"] and
                            self.direction_active_presses.get(pending["key_code"]) == pending["press_id"] and
                            pending["direction"] in self.direction_input)
                )
            return
        self.direction_input = set(physical_dirs)

    # 現在押下されている方向入力を集合で返す
    def get_directions_from_pressed(self, key):
        directions = set()
        for direction, keys in DIRECTION_KEY_GROUPS:
            if any(key.pressed[key_code] for key_code in keys):
                directions.add(direction)
        return directions

    # 矢印キーとWSADキーを同じ方向入力として判定する
    def input_up(self, key):
        return DIR_UP in self.direction_input

    # 矢印キーとWSADキーを同じ方向入力として判定する
    def input_down(self, key):
        return DIR_DOWN in self.direction_input

    # 矢印キーとWSADキーを同じ方向入力として判定する
    def input_left(self, key):
        return DIR_LEFT in self.direction_input

    # 矢印キーとWSADキーを同じ方向入力として判定する
    def input_right(self, key):
        return DIR_RIGHT in self.direction_input

    # いずれかの方向キー入力が物理的に押されているかを判定する
    def input_direction(self, key):
        return len(self.direction_physical) > 0

    # ミニマップ表示用の発見済み座標と特殊タイル座標の記録を初期化する
    def init_map_state(self):
        self.map_seen = [[False for j in range(DUNGEON_W)] for i in range(DUNGEON_H)]
        self.map_stairs = set()
        self.map_bosses = set()
        self.map_item_walls = set()
        self.map_event_walls = set()
        self.map_info_walls = set()
        self.map_check_walls = set()
        self.map_book_walls = set()
        self.map_cocoons = set()
        self.map_tboxes = set()
        self.map_wboxes = set()
        self.map_cure_floors = set()
        self.map_floor_warps = set()
        self.map_iboxes = set()
        self.map_grid_surface = pygame.Surface((DUNGEON_W, DUNGEON_H), pygame.SRCALPHA)
        self.map_grid_surface.fill((0, 0, 0, 120))
        self.map_surface = None
        self.map_surface_scale = None
        self.map_surface_size = None

    # 指定フロアの階段が重要イベント未達成でロック中かを判定する
    def is_stairs_locked(self, floor=None):
        check_floor = self.floor if floor is None else floor
        if check_floor not in LOCKED_STAIRS_ITEM_WALL_FLOORS:
            return False
        return any(7 in row for row in self.dungeon)

    # 初期武具セットを一式所持しているかを判定する
    def has_full_basic_set(self):
        return (
            self.pl_shield[0] > 0 and
            self.pl_armor[0] > 0 and
            self.pl_sword[0] > 0
        )

    # プレイヤーの生命・攻撃・魔力上限に適用する最大値を返す
    def get_player_stat_cap(self):
        return 9999

    # プレイヤー主要ステータスを上限内に収め、現在値が最大値を超えないよう補正する
    def clamp_player_core_stats(self):
        cap = self.get_player_stat_cap()
        self.pl_lifemax = max(1, min(cap, int(self.pl_lifemax)))
        self.pl_str = max(1, min(cap, int(self.pl_str)))
        self.pl_magmax = max(0, min(cap, int(self.pl_magmax)))
        self.pl_life = max(0, min(int(self.pl_life), self.pl_lifemax))
        self.pl_mag = max(0, min(int(self.pl_mag), self.pl_magmax))

    # 音量設定値をUIで扱う1から5の範囲に丸める
    def clamp_volume_level(self, level):
        try:
            value = int(level)
        except (TypeError, ValueError):
            value = 5
        return max(1, min(5, value))

    # 音量設定値1から5をpygameへ渡す0.0から1.0の実音量へ変換する
    def volume_level_to_value(self, level):
        clamped = self.clamp_volume_level(level)
        if clamped == 1:
            return 0.0
        return (clamped - 1) / 4

    # 現在のBGM音量とSE音量をpygameの再生中音源へ反映する
    def apply_audio_volumes(self):
        self.bgm_volume_level = self.clamp_volume_level(self.bgm_volume_level)
        self.se_volume_level = self.clamp_volume_level(self.se_volume_level)
        pygame.mixer.music.set_volume(self.volume_level_to_value(self.bgm_volume_level))
        if hasattr(self, "se") and self.se:
            se_volume = self.volume_level_to_value(self.se_volume_level)
            for sound in self.se:
                sound.set_volume(se_volume)

    # soundフォルダ内のBGMを音楽鑑賞メニュー用の固定順リストにする
    def build_music_entries(self):
        found = {os.path.basename(path) for path in glob.glob(self.path + "/sound/bgm_*")}
        ordered = [name for name in MUSIC_FILE_ORDER if name in found]
        ordered += sorted(found - set(ordered))
        return [{"file": name, "label": MUSIC_LABELS.get(name, name)} for name in ordered]

    # 音楽鑑賞メニューの全体解禁状況をJSONから読み込む
    def load_music_unlocks(self):
        music_files = {entry["file"] for entry in self.music_entries}
        self.unlocked_music = set(MUSIC_DEFAULT_UNLOCKED) & music_files
        path = self.path + "/savedata/music_unlocks.json"
        if os.path.exists(path):
            with open(path, "r") as f:
                data = json.load(f)
            self.unlocked_music.update(set(data["unlocked"]) & music_files)
        self.save_music_unlocks()

    # 音楽鑑賞メニューの全体解禁状況をJSONへ保存する
    def save_music_unlocks(self):
        path = self.path + "/savedata/music_unlocks.json"
        with open(path, "w") as f:
            json.dump({"unlocked": sorted(self.unlocked_music)}, f, ensure_ascii=False, indent=2)

    # 指定BGMを音楽鑑賞メニューで選択可能にする
    def unlock_music(self, filename):
        music_files = {entry["file"] for entry in self.music_entries}
        if filename in music_files and filename not in self.unlocked_music:
            self.unlocked_music.add(filename)
            self.save_music_unlocks()

    # 音楽鑑賞メニューやタイトル画面から指定BGMをループ再生する
    def play_music_file(self, filename):
        pygame.mixer.music.load(self.path + "/sound/" + filename)
        pygame.mixer.music.play(-1)
        self.apply_audio_volumes()

    # BGMファイルの長さをミリ秒で取得し、再利用のためキャッシュする
    def get_bgm_length_ms(self, path):
        if path not in self.bgm_length_ms_cache:
            self.bgm_length_ms_cache[path] =max (1 ,int (pygame .mixer .Sound (path ).get_length ()*1000 ))
        return self.bgm_length_ms_cache[path]

    # 保存したBGM再生位置を曲長の範囲内に丸め、ループ再開できる値にする
    def normalize_bgm_pos_ms(self, path, pos_ms):
        length_ms =self.get_bgm_length_ms (path )
        return pos_ms %length_ms

    # 消費アイテムの所持数を加算し、戦闘アイテムとワープは99個上限に収める
    def add_inventory_count(self, attr, amount):
        if amount == 0:
            return
        current = getattr(self, attr, 0)
        next_value = current + amount
        if attr in ("potion", "blazegem", "guard", "tool_warp"):
            next_value = min(99, next_value)
        setattr(self, attr, next_value)

    # 妖精で強化できるアイテムレベルの上限値を返す
    def get_fairy_upgrade_level_cap(self):
        return 20

    # 妖精イベントで選べる強化対象と、各対象が強化可能かを返す
    def get_fairy_upgrade_targets(self):
        cap = self.get_fairy_upgrade_level_cap()
        return [
            {"label": "傷薬（レベル {}）".format (self.potion_lv +1 ), "attr": "potion_lv", "can_upgrade": self.potion_lv < cap},
            {"label": "爆弾（レベル {}）".format (self.blazegem_lv +1 ), "attr": "blazegem_lv", "can_upgrade": self.blazegem_lv < cap},
            {"label": "守護（レベル {}）".format (self.guard_lv +1 ), "attr": "guard_lv", "can_upgrade": self.guard_lv < cap},
        ]

    # 妖精イベントで最初にカーソルを置ける強化可能項目のindexを返す
    def get_first_fairy_upgrade_choice(self):
        targets = self.get_fairy_upgrade_targets()
        for i, target in enumerate(targets):
            if target["can_upgrade"]:
                return i
        return -1

    # 守護使用時のダメージ倍率を、装備効果と守護レベルから計算する
    def get_guard_damage_multiplier(self, target="player"):
        if target == "player":
            return max(0.01, 0.35 - self.get_active_weapon_level("shield", 2) * 0.0018 - self.guard_lv * 0.005)
        else:
            return max(0.01, 0.35 - self.guard_lv * 0.005)

    # 現在のダンジョン内に存在する妖精タイルの座標を探して返す
    def find_fairy_position(self):
        for y in range(DUNGEON_H):
            for x in range(DUNGEON_W):
                if self.dungeon[y][x] == 11:
                    return (x, y)
        return None

    # 妖精出現対象フロアの空き床から1マスを選び、妖精タイルを配置する
    def place_fairy_for_floor(self):
        self.fairy_pos = None
        if self.floor % 10 not in FAIRY_FLOOR_MODS:
            return
        fairy_cells = [
            (x, y)
            for y in range(3, DUNGEON_H - 3)
            for x in range(3, DUNGEON_W - 3)
            if self.dungeon[y][x] == 0 and (x, y) != (self.pl_x, self.pl_y)
        ]
        if fairy_cells:
            fx, fy = random.choice(fairy_cells)
            self.dungeon[fy][fx] = 11
            self.fairy_pos = (fx, fy)

    # 妖精を消して、強化対象があれば強化イベント、なければ消滅メッセージを開始する
    def start_fairy_upgrade_event(self):
        if self.fairy_pos:
            fx, fy = self.fairy_pos
            if 0 <= fx < DUNGEON_W and 0 <= fy < DUNGEON_H and self.dungeon[fy][fx] == 11:
                self.dungeon[fy][fx] = 0
        self.fairy_pos = None
        if self.get_first_fairy_upgrade_choice() < 0:
            self.init_item_event(kind="fairy_upgrade_gone", lines=["神秘的な生き物は　どこかに消えていった"])
        else:
            self.init_item_event(kind="fairy_upgrade", lines=FAIRY_UPGRADE_TALK)
        self.idx = 131
        self.tmr = 0

    # プレイヤーが妖精と重なっている場合に妖精イベントを開始したかを返す
    def try_catch_fairy(self):
        if self.fairy_pos and (self.pl_x, self.pl_y) == self.fairy_pos:
            self.start_fairy_upgrade_event()
            return True
        return False

    # 妖精を上下左右の移動可能な床へ1歩ランダム移動させる
    def move_fairy_one_step(self):
        if not self.fairy_pos:
            return
        fx, fy = self.fairy_pos
        directions = [(0, -1), (1, 0), (0, 1), (-1, 0)]
        random.shuffle(directions)
        for dx, dy in directions:
            # 妖精は上下左右4方向のみ移動可能（斜め移動を禁止）
            if abs(dx) + abs(dy) != 1:
                continue
            nx = fx + dx
            ny = fy + dy
            if not (0 <= nx < DUNGEON_W and 0 <= ny < DUNGEON_H):
                continue
            if self.dungeon[ny][nx] == 0:
                self.dungeon[fy][fx] = 0
                self.dungeon[ny][nx] = 11
                self.fairy_pos = (nx, ny)
                return

    # 保存された装備スロットが未所持なら、同カテゴリの所持武具から装備先を決め直す
    def resolve_equipped_slot(self, group, slot_data):
        slot = int(slot_data)
        levels = getattr(self, WEAPON_LEVEL_ATTRS[group])
        if levels[slot] > 0:
            return slot
        for i, level in enumerate(levels):
            if level > 0:
                return i
        return 0

    # 盾・鎧・剣カテゴリの装備スロットをまとめて反映する
    def apply_equipped_slots(self, shield_slot=0, armor_slot=0, sword_slot=0):
        self.eq_shield = self.resolve_equipped_slot("shield", shield_slot)
        self.eq_armor = self.resolve_equipped_slot("armor", armor_slot)
        self.eq_sword = self.resolve_equipped_slot("sword", sword_slot)

    # 装備画面の0から8の表示indexを武具カテゴリとカテゴリ内slotへ変換する
    def weapon_index_to_group_slot(self, weapon_index):
        row = weapon_index // 3
        slot = weapon_index % 3
        if row == 0:
            return "shield", slot
        if row == 1:
            return "armor", slot
        return "sword", slot

    # 指定カテゴリ・slotの武具レベルを取得する
    def get_weapon_level(self, group, slot):
        if not (0 <= slot < 3):
            return 0
        levels = getattr(self, WEAPON_LEVEL_ATTRS[group])
        return levels[slot]

    # 指定武具が現在装備中ならレベルを返し、未装備なら0を返す
    def get_active_weapon_level(self, group, slot):
        if getattr(self, EQUIP_SLOT_ATTRS[group]) != slot:
            return 0
        return self.get_weapon_level(group, slot)

    # 武具カテゴリとslotからWPN_NAMEなどで使う武具IDへ変換する
    def get_weapon_id(self, group, slot):
        if group not in ("shield", "armor", "sword") or not (0 <= slot < 3):
            return -1
        group_offset = {"shield": 0, "armor": 1, "sword": 2}[group]
        return slot * 3 + group_offset

    # 武具カテゴリとslotから表示用の武具名を取得する
    def get_weapon_name(self, group, slot):
        weapon_id = self.get_weapon_id(group, slot)
        if 0 <= weapon_id < len(WPN_NAME):
            return WPN_NAME[weapon_id]
        return "？"

    # 装備画面の表示indexが現在装備中の武具かを判定する
    def is_weapon_equipped_index(self, weapon_index):
        group, slot = self.weapon_index_to_group_slot(weapon_index)
        return getattr(self, EQUIP_SLOT_ATTRS[group]) == slot

    # 装備画面で選択された所持武具を該当カテゴリの装備として反映する
    def equip_weapon_index(self, weapon_index):
        group, slot = self.weapon_index_to_group_slot(weapon_index)
        if self.get_weapon_level(group, slot) <= 0:
            return False
        setattr(self, EQUIP_SLOT_ATTRS[group], slot)
        return True

    # パラメータウィンドウに表示する装備中武具名とレベル表記を作る
    def get_equipped_weapon_text(self, group, fallback_label):
        slot = getattr(self, EQUIP_SLOT_ATTRS[group])
        level = self.get_weapon_level(group, slot)
        if level <= 0:
            return f"{fallback_label}　-"
        return f"{self.get_weapon_name(group, slot)} Lv.{level}"

    # 現在装備中の盾と鎧のレベル合計を防御値として返す
    def get_equipped_defence(self):
        shield_lv = self.get_weapon_level("shield", self.eq_shield)
        armor_lv = self.get_weapon_level("armor", self.eq_armor)
        return shield_lv + armor_lv

    # 戦闘中の自動装備で元に戻すため、現在装備を復元用に保存する
    def start_battle_equip_session(self):
        self.battle_restore_eq_shield = self.eq_shield
        self.battle_restore_eq_armor = self.eq_armor
        self.battle_restore_eq_sword = self.eq_sword
        self.battle_auto_equip_used = False

    # 自動装備で一時変更した装備を、使用直前の装備状態へ戻す
    def restore_battle_equip_session(self):
        if not self.battle_auto_equip_used:
            return
        self.apply_equipped_slots(
            self.battle_restore_eq_shield,
            self.battle_restore_eq_armor,
            self.battle_restore_eq_sword,
        )
        self.update_player_images()
        self.battle_auto_equip_used = False

    # 条件を満たす武具を一時装備し、復元が必要な状態として記録する
    def try_auto_equip_slot(self, group, slot):
        if self.get_weapon_level(group, slot) <= 0:
            return False
        if getattr(self, EQUIP_SLOT_ATTRS[group]) == slot:
            return False
        self.battle_restore_eq_shield = self.eq_shield
        self.battle_restore_eq_armor = self.eq_armor
        self.battle_restore_eq_sword = self.eq_sword
        setattr(self, EQUIP_SLOT_ATTRS[group], slot)
        self.update_player_images()
        self.battle_auto_equip_used = True
        return True

    # 戦闘コマンドと設定に応じて、対応する武具を自動装備する
    def apply_auto_equip_for_battle_command(self, cmd):
        if cmd == 0 and self.auto_equip_attack_sword:
            self.try_auto_equip_slot("sword", 0)
        elif cmd == 1 and self.auto_equip_magic_staff:
            self.try_auto_equip_slot("sword", 1)
        elif cmd == 2 and self.auto_equip_potion_armor:
            self.try_auto_equip_slot("armor", 2)
        elif cmd == 3 and self.auto_equip_bomb_cannon:
            self.try_auto_equip_slot("sword", 2)
        elif cmd == 4 and self.auto_equip_guard_shield:
            self.try_auto_equip_slot("shield", 2)

    # 敵側の状態異常・特殊行動など、戦闘単位の一時値を初期化する
    def reset_enemy_battle_params(self):
        self.emy_skip_turn =False
        self.enemy_poison_fail_count =0
        self.enemy_powup_fail_count =0
        self.emy_poison =0
        self.emy_defence =False

    # 死亡した階・戦闘種別・敵IDから敗北画面に出す攻略ヒントIDを決める
    def get_death_hint_id(self):
        fixed_hints ={
            7 :"enemy_7",
            110 :"boss_110",
            111 :"boss_111",
            112 :"boss_112",
            113 :"boss_113",
            114 :"boss_114",
            115 :"boss_115",
            116 :"boss_116",
            118 :"boss_118",
        }
        if self.emy_typ in fixed_hints :
            return fixed_hints [self.emy_typ ]
        if self.emy_typ ==119 :
            return random .choice (["boss_119_a","boss_119_b"])
        if self.emy_typ ==120 :
            return random .choice (["boss_120_a","boss_120_b"])
        auto_settings =[
            setting for setting in self.get_auto_equip_settings ()
            if setting ["type"]=="bool" and setting ["enabled"]
        ]
        if self.boss ==0 and self.floor >=31 and any (not getattr (self ,setting ["attr"]) for setting in auto_settings ):
            return "normal_auto_equip_off"
        return "default"

    # プレイヤー側の守護・毒・力ためなど、戦闘単位の一時値を初期化する
    def reset_player_battle_params(self):
        self.btl_cmd =0
        self.guard_remain =0
        self.poison =0
        self.poison_new_this_turn =False
        self.player_frozen_next_turn =False
        self.powup =1
        self.madoka =0
        self.emy_powup =1
        self.powup_new_this_turn =False
        self.emy_powup_new_this_turn =False
        self.pl_burn_turns =0
        self.burn_turns =0
        self.inferno =0
        self.boss_mode = "normal"
        self.change =0

    # ターン終了時にプレイヤー側の継続状態を1ターン分進める
    def advance_player_status_turn_end(self):
        self.guard_remain =max (self.guard_remain -1 ,0 )
        if self.poison_new_this_turn :
            self.poison_new_this_turn =False
        else:
            self.poison =max (self.poison -1 ,0 )
        self.pl_burn_turns =max (self.pl_burn_turns -1 ,0 )

    # 敵に付与された毒ダメージを処理し、撃破時は勝利状態へ遷移する
    def resolve_enemy_poison_tick(self):
        if self.emy_poison <= 0:
            return 0
        dmg = self.emy_poison * 40
        self.set_message (f"　敵への毒 {dmg}ダメージ！")
        self.emy_life =self.emy_life -dmg
        self.emy_blink =2
        self.emy_poison =max (self.emy_poison -1 ,0)
        if self.emy_life <=0 :
            self.emy_life =0
            self.idx =241
            self.tmr =0
            return 2
        return 1

    # アイアンドウブ撃破時に強化素材を落とす通常戦かを判定する
    def should_drop_iron_upgrade(self):
        return self.boss ==0 and self.emy_typ ==12

    # 装備画面の表示indexを武具IDへ変換する
    def display_index_to_weapon_id(self, weapon_index):
        group, slot = self.weapon_index_to_group_slot(weapon_index)
        return self.get_weapon_id(group, slot)

    # 所持武具の状態に応じてフィールド上の主人公画像セットを切り替える
    def update_player_images(self):
        if self.has_full_basic_set():
            self.imgPlayer = self.imgPlayerBase1
        else:
            self.imgPlayer = self.imgPlayerBase0

    # 指定階層帯の床・壁・繭画像を読み込み、描画用アセットへ反映する
    def set_floor_assets(self, floor_index, floor_value):
        self.floor_variants = load_floor_variants(self.path, floor_index)
        if not self.floor_variants:
            self.floor_variants = [self.imgFloor[0]]
        self.floor_variants_flipped = [pygame.transform.flip(img, True, False) for img in self.floor_variants]
        self.imgFloor[0] = self.floor_variants[0]
        self.imgFloor[2] = pygame.image.load(self.path + "/image/cocoon/cocoon" + str(floor_index) + ".png")
        wall_set = (floor_value - 1) // 10
        self.wall_variantsA = load_wall_variants(self.path, "wallA", wall_set)
        if not self.wall_variantsA:
            self.wall_variantsA = [self.imgWall]
        self.wall_variantsB = [make_wall_top(img) for img in self.wall_variantsA]
        self.imgWall = self.wall_variantsA[0]
        self.imgWall2 = self.wall_variantsB[0]
        event_path = os.path.join(self.path, "image", "wall", "wallA{}_event.png".format(wall_set))
        self.wall_event = pygame.image.load(event_path)
        check_path = os.path.join(self.path, "image", "wall", "wallA{}_check.png".format(wall_set))
        self.wall_check = pygame.image.load(check_path) if os.path.exists(check_path) else None
        book_path = os.path.join(self.path, "image", "wall", "wallA{}_book.png".format(wall_set))
        self.wall_book = pygame.image.load(book_path) if os.path.exists(book_path) else None

    # 現在階に合わせて床・壁・繭画像を設定する
    def set_floor_assets_for_current_floor(self):
        floor_value = self.floor
        floor_index = (floor_value - 1) // 10
        self.set_floor_assets(floor_index, floor_value)

    # 階層移動演出で表示する移動先フロアの床・壁・繭画像を設定する
    def set_floor_assets_for_transition(self, floor_value):
        floor_index = (floor_value - 1) // 10
        self.set_floor_assets(floor_index, floor_value)

    # プレイヤーが向いている1マス先のタイルIDを返す
    def get_front_tile_id(self):
        dx = 0
        dy = 0
        if self.pl_d == 0:
            dy = -1
        elif self.pl_d == 1:
            dy = 1
        elif self.pl_d == 2:
            dx = -1
        elif self.pl_d == 3:
            dx = 1
        tx = self.pl_x + dx
        ty = self.pl_y + dy
        if 0 <= tx < DUNGEON_W and 0 <= ty < DUNGEON_H:
            return self.dungeon[ty][tx]
        return None

    # 現在マップ上に通常繭または真実の繭が残っていないかを判定する
    def all_cocoons_cleared(self):
        return all((2 not in row) and (10 not in row) for row in self.dungeon)

    # チュートリアルで必要アクションの達成状態を初期値で作る
    def default_tutorial_progress(self):
        return {
            "room1_info_talked": False,
            "room2_chest_opened": False,
            "room3_enemy_defeated": False,
            "room4_item_obtained": False,
            "room4_item_used": False,
            "room5_enemy_defeated": False,
        }

    # チュートリアル専用の座標・進行・戦闘管理状態を初期化する
    def reset_tutorial_runtime(self):
        self.tutorial_enabled = False
        self.tutorial_wall_stage = {}
        self.tutorial_gate_pos = {}
        self.tutorial_stairs_pos = None
        self.tutorial_room2_chest_pos = None
        self.tutorial_room3_truth_pos = None
        self.tutorial_room4_item_pos = None
        self.tutorial_room5_enemy_pos = None
        self.tutorial_progress = self.default_tutorial_progress()
        self.tutorial_active_stage = 0
        self.tutorial_pending_battle = ""

    # JSONなどから読んだ2要素の座標データをタプルへ変換する
    def parse_pos(self, value):
        if (isinstance(value, (list, tuple)) and len(value) == 2 and
                all(isinstance(v, int) for v in value)):
            return (value[0], value[1])
        return None

    # 固定マップJSONを読み込み、標準サイズへパディングし座標も補正する
    def load_fixed_floor_data(self, floor_value):
        if self.extra_stage >0:
            filename ="extra.json"
        elif floor_value in (1 ,100):
            filename ="floor_{}.json".format(floor_value)
        else:
            return None
        floor_path = os.path.join(self.path, "fixed_maps", filename)
        with open(floor_path, "r") as f:
            data = json.load(f)
        dungeon = data.get("dungeon")
        # For floor 1 and 100, accept any valid dungeon size (not restricted to DUNGEON_H/W)
        if isinstance(dungeon, list) and len(dungeon) > 0 and all(isinstance(row, list) and len(row) > 0 for row in dungeon):
            # Pad the dungeon to standard size if needed
            padded_dungeon, offset = self.pad_dungeon_to_standard_size(dungeon)
            data["dungeon"] = padded_dungeon
            data["_dungeon_offset"] = offset
            
            # Adjust all coordinates if padding was applied
            if offset != (0, 0):
                offset_x, offset_y = offset
                
                # Adjust pl_start
                if "pl_start" in data:
                    data["pl_start"] = (data["pl_start"][0] + offset_x, data["pl_start"][1] + offset_y)
                
                # Adjust fixed item wall position if it exists
                if "item_wall_pos" in data:
                    data["item_wall_pos"] = (data["item_wall_pos"][0] + offset_x, data["item_wall_pos"][1] + offset_y)
                if "event_wall_pos" in data:
                    data["event_wall_pos"] = (data["event_wall_pos"][0] + offset_x, data["event_wall_pos"][1] + offset_y)
                if "info_wall_pos" in data:
                    data["info_wall_pos"] = (data["info_wall_pos"][0] + offset_x, data["info_wall_pos"][1] + offset_y)
                if "floor_warp_pos" in data:
                    data["floor_warp_pos"] = (data["floor_warp_pos"][0] + offset_x, data["floor_warp_pos"][1] + offset_y)
                if "item_walls" in data and isinstance(data["item_walls"], list):
                    for entry in data["item_walls"]:
                        if isinstance(entry, dict) and "pos" in entry:
                            entry["pos"] = [entry["pos"][0] + offset_x, entry["pos"][1] + offset_y]
                
                # Adjust all tutorial coordinates
                if "tutorial" in data and isinstance(data["tutorial"], dict):
                    tutorial = data["tutorial"]
                    
                    # Adjust wall_stages
                    if "wall_stages" in tutorial:
                        for entry in tutorial["wall_stages"]:
                            if isinstance(entry, dict) and "pos" in entry:
                                entry["pos"] = [entry["pos"][0] + offset_x, entry["pos"][1] + offset_y]
                    
                    # Adjust gates
                    if "gates" in tutorial:
                        for entry in tutorial["gates"]:
                            if isinstance(entry, dict) and "pos" in entry:
                                entry["pos"] = [entry["pos"][0] + offset_x, entry["pos"][1] + offset_y]
                    
                    # Adjust stairs_pos
                    if "stairs_pos" in tutorial and tutorial["stairs_pos"]:
                        tutorial["stairs_pos"] = [tutorial["stairs_pos"][0] + offset_x, tutorial["stairs_pos"][1] + offset_y]
                    
                    # Adjust room chest positions
                    if "room2_chest" in tutorial and tutorial["room2_chest"]:
                        tutorial["room2_chest"] = [tutorial["room2_chest"][0] + offset_x, tutorial["room2_chest"][1] + offset_y]
                    
                    if "room3_truth_cocoon" in tutorial and tutorial["room3_truth_cocoon"]:
                        tutorial["room3_truth_cocoon"] = [tutorial["room3_truth_cocoon"][0] + offset_x, tutorial["room3_truth_cocoon"][1] + offset_y]
                    
                    if "room4_item_cocoon" in tutorial and tutorial["room4_item_cocoon"]:
                        tutorial["room4_item_cocoon"] = [tutorial["room4_item_cocoon"][0] + offset_x, tutorial["room4_item_cocoon"][1] + offset_y]
                    
                    if "room5_enemy_cocoon" in tutorial and tutorial["room5_enemy_cocoon"]:
                        tutorial["room5_enemy_cocoon"] = [tutorial["room5_enemy_cocoon"][0] + offset_x, tutorial["room5_enemy_cocoon"][1] + offset_y]
            return data
        return None

    # 小さい固定マップを壁で囲んで標準ダンジョンサイズの中央に配置する
    def pad_dungeon_to_standard_size(self, dungeon):
        """Pad a dungeon to DUNGEON_H x DUNGEON_W by adding walls around it.
        Returns (padded_dungeon, (offset_x, offset_y))"""
        if len(dungeon) == DUNGEON_H and len(dungeon[0]) == DUNGEON_W:
            return dungeon, (0, 0)
        
        # Create a new dungeon filled with walls (9)
        padded = [[9 for _ in range(DUNGEON_W)] for _ in range(DUNGEON_H)]
        
        # Calculate offset to center the original dungeon
        orig_h = len(dungeon)
        orig_w = len(dungeon[0])
        offset_y = (DUNGEON_H - orig_h) // 2
        offset_x = (DUNGEON_W - orig_w) // 2
        
        # Copy the original dungeon into the center
        for y in range(orig_h):
            for x in range(orig_w):
                if offset_y + y < DUNGEON_H and offset_x + x < DUNGEON_W:
                    padded[offset_y + y][offset_x + x] = dungeon[y][x]
        
        return padded, (offset_x, offset_y)

    # 現在階または移動演出中の階層名を、通常階層/Extraに応じて作る
    def get_floor_display_text(self, floor_value=None):
        if self.extra_stage >0:
            return "Extra {}".format(self.extra_stage)
        if floor_value is None:
            floor_value =self.floor
        return "地下 {}階".format(floor_value)

    # Extraステージ用の固定マップを読み込み、開始位置と描画状態を初期化する
    def start_extra_stage(self, stage, play_bgm=True):
        self.extra_stage =stage
        self.floor =100
        self.boss =0
        self.truth_fragment_drop_battle =False
        self.growth_essence_drop_battle =False
        self.save_from_stair =False
        self.save_from_boss_talk =False
        self.floor_transition_target =None
        self.floor_transition_delta =1
        self.floor_title_active =False
        self.set_floor_assets_for_current_floor ()
        self.make_dungeon ()
        self.put_event ()
        self.reset_player_battle_params ()
        self.reset_enemy_battle_params ()
        if play_bgm:
            self.move_bgm_path =self.path +"/sound/bgm_9.mp3"
            self.move_bgm_pos_ms =0
            self.move_bgm_start_time =time .time ()
            self.unlock_music (os.path.basename (self.move_bgm_path ))
            pygame .mixer .music .load (self.move_bgm_path )
            pygame .mixer .music .play (-1 )

    # floor_1.jsonのチュートリアル定義から壁・ゲート・イベント座標を初期化する
    def setup_tutorial_floor(self, progress_data=None):
        self.reset_tutorial_runtime()
        if self.floor != 1 or not self.fixed_floor_data:
            return
        tutorial = self.fixed_floor_data.get("tutorial")
        if not isinstance(tutorial, dict):
            return
        self.tutorial_enabled = True
        for entry in tutorial.get("wall_stages", []):
            if not isinstance(entry, dict):
                continue
            stage = entry.get("stage")
            pos = self.parse_pos(entry.get("pos"))
            if isinstance(stage, int) and pos:
                self.tutorial_wall_stage[pos] = stage
                wx, wy = pos
                if 0 <= wx < DUNGEON_W and 0 <= wy < DUNGEON_H:
                    if self.dungeon[wy][wx] in (7, 9, 13):
                        self.dungeon[wy][wx] = 13
        for entry in tutorial.get("gates", []):
            if not isinstance(entry, dict):
                continue
            stage = entry.get("stage")
            pos = self.parse_pos(entry.get("pos"))
            if isinstance(stage, int) and pos:
                self.tutorial_gate_pos[stage] = pos
        self.tutorial_stairs_pos = self.parse_pos(tutorial.get("stairs_pos"))
        self.tutorial_room2_chest_pos = self.parse_pos(tutorial.get("room2_chest"))
        self.tutorial_room3_truth_pos = self.parse_pos(tutorial.get("room3_truth_cocoon"))
        self.tutorial_room4_item_pos = self.parse_pos(tutorial.get("room4_item_cocoon"))
        self.tutorial_room5_enemy_pos = self.parse_pos(tutorial.get("room5_enemy_cocoon"))
        if isinstance(progress_data, dict):
            progress = self.default_tutorial_progress()
            for key in ("room1_info_talked", "room2_chest_opened", "room3_enemy_defeated", "room4_item_obtained", "room4_item_used", "room5_enemy_defeated"):
                if key in progress_data:
                    progress[key] = bool(progress_data[key])
            self.tutorial_progress = progress
        else:
            self.tutorial_progress = self.default_tutorial_progress()
        self.tutorial_active_stage = 0
        self.tutorial_pending_battle = ""
        self.update_tutorial_floor_state()

    # チュートリアルの必要アクション達成状態をセーブ用dictとして返す
    def tutorial_save_data(self):
        if not self.tutorial_enabled:
            return None
        return {
            "room1_info_talked": self.tutorial_progress["room1_info_talked"],
            "room2_chest_opened": self.tutorial_progress["room2_chest_opened"],
            "room3_enemy_defeated": self.tutorial_progress["room3_enemy_defeated"],
            "room4_item_obtained": self.tutorial_progress["room4_item_obtained"],
            "room4_item_used": self.tutorial_progress["room4_item_used"],
            "room5_enemy_defeated": self.tutorial_progress["room5_enemy_defeated"],
        }

    # 指定座標のチュートリアルinfoWallが何番目の説明かを返す
    def tutorial_stage_for_wall(self, pos):
        if not self.tutorial_enabled:
            return 0
        return self.tutorial_wall_stage.get(pos, 0)

    # 指定ステージのチュートリアル説明文をeventWall会話として開始する
    def init_tutorial_talk(self, stage):
        lines = TUTORIAL_WALL_TALK.get(stage)
        if not lines:
            return False
        self.event_talk_lines = lines
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = pygame.time.get_ticks()
        self.tutorial_active_stage = stage
        if stage ==1:
            self.tutorial_progress ["room1_info_talked"]=True
            self.update_tutorial_floor_state ()
        return True

    # チュートリアルの達成状況に応じてゲートと階段の開閉を反映する
    def update_tutorial_floor_state(self):
        if not self.tutorial_enabled:
            return
        open_rules = {
            1: self.tutorial_progress["room1_info_talked"],
            2: self.tutorial_progress["room2_chest_opened"],
            3: self.tutorial_progress["room3_enemy_defeated"],
            4: self.tutorial_progress["room4_item_obtained"] and self.tutorial_progress["room4_item_used"],
            5: self.tutorial_progress["room5_enemy_defeated"],
        }
        for stage, pos in self.tutorial_gate_pos.items():
            x, y = pos
            if 0 <= x < DUNGEON_W and 0 <= y < DUNGEON_H:
                self.dungeon[y][x] = 0 if open_rules.get(stage, False) else 9
        if self.tutorial_stairs_pos:
            sx, sy = self.tutorial_stairs_pos
            if 0 <= sx < DUNGEON_W and 0 <= sy < DUNGEON_H:
                self.dungeon[sy][sx] = 3 if self.tutorial_progress["room5_enemy_defeated"] else 0

    # 現在のボスに対応する戦闘前または戦闘後の会話を準備する
    def init_boss_talk(self, mode="init"):
        if self.extra_stage >0:
            self.boss_talk_kind =mode
            self.emy_typ =120 +self.extra_stage %3
            self.boss_talk_lines =EXTRA_BOSS_TALK [self.emy_typ ]
            self.boss_talk_index =0
            self.boss_talk_char_count =0
            self.boss_talk_last_tick =pygame.time.get_ticks()
            return
        boss_floor = self.floor
        boss_id = 9 + int(boss_floor // 10)
        boss_map_id = boss_id - 10
        self.boss_talk_kind = mode
        if mode == "end":
            talk_table = BOSS_END_TALK
        else:
            talk_table = BOSS_INIT_TALK
        self.boss_talk_lines = talk_table.get(boss_map_id, [])
        self.boss_talk_index = 0
        self.boss_talk_char_count = 0
        self.boss_talk_last_tick = pygame.time.get_ticks()

    # 最終ボス撃破後の通常エンドまたは真エンド会話を準備する
    def init_last_talk(self, mode=1):
        self.last_talk_mode = mode
        if mode == 2: # 真エンドの会話
            self.boss_talk_lines = BOSS_LASTTALK2
        else: # ノーマルエンドの会話
            self.boss_talk_lines = BOSS_LASTTALK1
        self.boss_talk_index = 0
        self.boss_talk_char_count = 0
        self.boss_talk_last_tick = pygame.time.get_ticks()

    # itemWallや妖精など、選択肢付き/会話付きイベントの共通状態を初期化する
    def init_item_event(self, kind=None, reward_count=3, lines=None):
        self.item_event_phase = 0
        self.item_choice = 0
        self.item_reward = None
        self.item_event_popup_timer = 0
        self.item_talk_index = 0
        self.item_talk_char_count = 0
        self.item_talk_last_tick = pygame.time.get_ticks()
        self.item_reward_count = reward_count
        if kind is None:
            kind = "item"
        self.item_event_kind = kind
        if lines is not None:
            self.item_talk_lines = lines
        else:
            self.item_talk_lines = [
                "おお　あわれなニンゲンよ。\nそなたに恵みを　授けよう",
            ]

    # 固定マップに複数あるitemWallの位置別報酬設定を取得する
    def get_fixed_item_wall_event(self, pos):
        if not self.fixed_floor_data:
            return None
        for entry in self.fixed_floor_data.get("item_walls", []):
            if isinstance(entry, dict) and self.parse_pos(entry.get("pos")) == pos:
                return entry
        return None

    # 未入手のしんじつのかけらがある階を、100階infoWallで表示する文章へ変換する
    def get_missing_truth_fragment_lines(self):
        missing = [floor for floor in range(1, 101) if floor not in self.truth_fragment_floors]
        if not missing:
            return ["しんじつのかけらは　すべての階で　入手済みだ"]
        floor_lines = []
        for i in range(0, len(missing), 8):
            floors = "、".join(f"{floor}階" for floor in missing[i:i + 8])
            floor_lines.append(floors)
        lines = ["しんじつのかけらを　まだ入手していない階は　次の通りだ\n" + "\n".join(floor_lines[:2])]
        for i in range(2, len(floor_lines), 3):
            lines.append("\n".join(floor_lines[i:i + 3]))
        return lines

    # 現在のitemWall種別に応じて、選択肢と付与アイテム情報を返す
    def get_item_wall_rewards(self):
        if self.item_event_kind == "item":
            return [
                {"label": "傷薬", "attr": "potion", "treasure": 0},
                {"label": "爆弾", "attr": "blazegem", "treasure": 1},
                {"label": "守護", "attr": "guard", "treasure": 2},
            ]
        if self.item_event_kind == "item_upgrade":
            return [
                {"label": TRE_NAME[8], "attr": "tool_shield_harden", "treasure": 8},
                {"label": TRE_NAME[9], "attr": "tool_armor_patch", "treasure": 9},
                {"label": TRE_NAME[7], "attr": "tool_sword_polish", "treasure": 7},
            ]
        return []

    # 現在階に対応するeventWall会話を読み込み、文字送り状態を初期化する
    def init_event_talk(self):
        self.tutorial_active_stage = 0
        talk_floor = self.floor
        event_id = (talk_floor - 1) // 10
        if 0 <= event_id < len(EVENT_TALK):
            self.event_talk_lines = EVENT_TALK[event_id]
        else:
            self.event_talk_lines = ["Event talk missing."]
        if talk_floor ==14:
            self.empty_can =1
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = pygame.time.get_ticks()

    # 現在階に対応するinfoWall会話を読み込み、文字送り状態を初期化する
    def init_info_talk(self):
        self.tutorial_active_stage = 0
        if self.floor ==100:
            self.event_talk_lines =self.get_missing_truth_fragment_lines ()
            self.event_talk_index =0
            self.event_talk_char_count =0
            self.event_talk_last_tick =pygame.time.get_ticks()
            return
        talk_floor = self.floor
        talk = INFO_TALK.get(talk_floor, "古い壁画だ。文字がかすれていて読み取れない。")
        if isinstance(talk, str):
            self.event_talk_lines = [talk]
        elif isinstance(talk, list):
            self.event_talk_lines = [str(line) for line in talk]
        else:
            self.event_talk_lines = [str(talk)]
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = pygame.time.get_ticks()

    # 現在階に対応するcheckWall会話を読み込み、文字送り状態を初期化する
    def init_check_talk(self):
        self.tutorial_active_stage = 0
        talk = WALL_CHECK.get(self.floor, "壁には　何も書かれていない。")
        if isinstance(talk, str):
            self.event_talk_lines = [talk]
        elif isinstance(talk, list):
            self.event_talk_lines = [str(line) for line in talk]
        else:
            self.event_talk_lines = [str(talk)]
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = pygame.time.get_ticks()

    # 現在階に対応するbookWall会話を読み込み、文字送り状態を初期化する
    def init_book_talk(self):
        self.tutorial_active_stage = 0
        talk = WALL_BOOK.get(self.floor, [""])
        self.wall_book_read_floors.add(self.floor)
        if isinstance(talk, str):
            self.event_talk_lines = [talk]
        elif isinstance(talk, list):
            self.event_talk_lines = [str(line) for line in talk]
        else:
            self.event_talk_lines = [str(talk)]
        self.event_talk_return_idx =100
        self.event_talk_return_tmr =0
        self.event_talk_index = 0
        self.event_talk_char_count = 0
        self.event_talk_last_tick = pygame.time.get_ticks()

    # ダンジョン上に描画するボス用マップ画像を階層に応じて読み込みキャッシュする
    def get_boss_map_image(self):
        cache_key = "lastboss_map" if self.floor ==100 and self.extra_stage ==0 else "boss_map"
        if cache_key not in self.boss_map_cache:
            filename = "lastboss_map.png" if self.floor ==100 and self.extra_stage ==0 else "boss_map.png"
            path = self.path + "/image/" +filename
            self.boss_map_cache[cache_key] = pygame.image.load(path)
        return self.boss_map_cache[cache_key]

    # 現在のボスIDとモードから戦闘中に表示するボス画像パスを作る
    def get_boss_image_path(self):
        boss_id =self.emy_typ -110
        suffix =""
        if boss_id ==2 and (self.boss_mode =="fire" or self.burn_turns >0 ):
            suffix ="_fire"
        elif boss_id in (8 ,12 )and self.boss_mode in ("fire","ice"):
            suffix ="_"+self.boss_mode
        return self.path +"/image/boss/boss_"+str (boss_id )+suffix +".png"

    # 現在のボス画像を読み込み、画面サイズに合わせた描画座標を決める
    def load_current_boss_image(self):
        path =self.get_boss_image_path ()
        if self.boss_image_path ==path:
            return
        self.imgEnemy =pygame .image .load (path )
        screen =pygame .display .get_surface ()
        screen_w ,screen_h =screen .get_size ()
        self.emy_x =screen_w //2 -self.imgEnemy .get_width ()//2
        self.emy_y =1.45 *screen_h //2 -self.imgEnemy .get_height ()
        self.boss_image_path =path

    # マップ上の撃破済みボスタイルを階段タイルへ置き換える
    def replace_boss_with_stairs(self):
        for y, row in enumerate(self.dungeon):
            for x, tile in enumerate(row):
                if tile ==12:
                    self.dungeon[y][x] =3
                    if self.map_bosses is not None:
                        self.map_bosses.discard((x, y))
                    if self.map_stairs is not None:
                        self.map_stairs.add((x, y))
                    self.stair_prompted =False
                    return True
        return False

    # ランダム生成で分断された床領域を通路でつなぎ、階段到達不能を防ぐ
    def connect_floor_areas(self):
        def collect_components():
            visited =set ()
            components =[]
            for y in range (DUNGEON_H ):
                for x in range (DUNGEON_W ):
                    if self.dungeon [y ][x ]!=0 or (x ,y )in visited:
                        continue
                    component =[]
                    stack =[(x ,y )]
                    visited .add ((x ,y ))
                    while stack:
                        cx ,cy =stack .pop ()
                        component .append ((cx ,cy ))
                        for dx ,dy in ((1 ,0 ),(-1 ,0 ),(0 ,1 ),(0 ,-1 )):
                            nx ,ny =cx +dx ,cy +dy
                            if (0 <=nx <DUNGEON_W and 0 <=ny <DUNGEON_H and
                                self.dungeon [ny ][nx ]==0 and (nx ,ny )not in visited):
                                visited .add ((nx ,ny ))
                                stack .append ((nx ,ny ))
                    components .append (component )
            return sorted (components ,key =len ,reverse =True )

        def component_anchor (component ):
            center_x =sum (x for x ,y in component )//len (component )
            center_y =sum (y for x ,y in component )//len (component )
            return min (component ,key =lambda pos: abs (pos [0 ]-center_x )+abs (pos [1 ]-center_y ))

        def carve_floor (cx ,cy ):
            for yy in range (max (1 ,cy -1 ),min (DUNGEON_H -1 ,cy +2 )):
                for xx in range (max (1 ,cx -1 ),min (DUNGEON_W -1 ,cx +2 )):
                    self.dungeon [yy ][xx ]=0

        def carve_corridor (start ,goal ):
            sx ,sy =start
            gx ,gy =goal
            if random .randint (0 ,1 )==0:
                for x in range (min (sx ,gx ),max (sx ,gx )+1 ):
                    carve_floor (x ,sy )
                for y in range (min (sy ,gy ),max (sy ,gy )+1 ):
                    carve_floor (gx ,y )
            else:
                for y in range (min (sy ,gy ),max (sy ,gy )+1 ):
                    carve_floor (sx ,y )
                for x in range (min (sx ,gx ),max (sx ,gx )+1 ):
                    carve_floor (x ,gy )

        while True:
            components =collect_components ()
            if len (components )<=1:
                return
            main_anchor =component_anchor (components [0 ])
            for component in components [1:]:
                carve_corridor (main_anchor ,component_anchor (component ))

    # 迷路グリッド上の行き止まりを隣接通路へつなぎ、一本道を減らす
    def braid_maze_dead_ends(self, maze):
        if DUNGEON_DEAD_END_BRAID_RATE <=0:
            return set ()
        height =len (maze )
        width =len (maze [0 ])
        dirs =[(0 ,-1 ),(1 ,0 ),(0 ,1 ),(-1 ,0 )]
        braided_cells =set ()
        for _ in range (2 ):
            dead_ends =[]
            for y in range (1 ,height -1 ):
                for x in range (1 ,width -1 ):
                    if maze [y ][x ]!=0:
                        continue
                    open_count =sum (
                        1 for dx ,dy in dirs
                        if maze [y +dy ][x +dx ]==0
                    )
                    if open_count ==1:
                        dead_ends .append ((x ,y ))
            if not dead_ends:
                break
            random .shuffle (dead_ends )
            carved =False
            for x ,y in dead_ends:
                if random .random ()>DUNGEON_DEAD_END_BRAID_RATE:
                    continue
                open_count =sum (
                    1 for dx ,dy in dirs
                    if maze [y +dy ][x +dx ]==0
                )
                if open_count !=1:
                    continue
                candidates =[]
                for dx ,dy in dirs:
                    wall_x =x +dx
                    wall_y =y +dy
                    beyond_x =x +dx *2
                    beyond_y =y +dy *2
                    if not (1 <=wall_x <width -1 and 1 <=wall_y <height -1 ):
                        continue
                    if not (1 <=beyond_x <width -1 and 1 <=beyond_y <height -1 ):
                        continue
                    if maze [wall_y ][wall_x ]==1 and maze [beyond_y ][beyond_x ]==0:
                        candidates .append ((wall_x ,wall_y ))
                if candidates:
                    wall_x ,wall_y =random .choice (candidates )
                    maze [wall_y ][wall_x ]=0
                    braided_cells .add ((wall_x ,wall_y ))
                    carved =True
            if not carved:
                break
        return braided_cells

    # 固定マップまたはランダム生成により現在階のダンジョン配列を作成する
    def make_dungeon (self ,ignore_fixed =False ):
        self.fixed_floor_data = None
        self.last_talk_mode = 1
        self.reset_tutorial_runtime()
        rule_floor = self.floor
        fixed_data =None if ignore_fixed else self.load_fixed_floor_data(self.floor)
        if fixed_data:
            self.dungeon = fixed_data["dungeon"]
            self.fixed_floor_data = fixed_data
            self.init_floor_variant_map()
            self.init_wall_variant_map()
            self.init_floor_flip_map()
            self.init_map_state()
            return
        XP =[0 ,1 ,0 ,-1 ]
        YP =[-1 ,0 ,1 ,0 ]
        cell = 9
        center = 4
        hall_half = 1
        maze_w =MAZE_W
        maze_h =MAZE_H
        dungeon_w =maze_w *cell
        dungeon_h =maze_h *cell
        offset_x =(DUNGEON_W -dungeon_w )//2
        offset_y =(DUNGEON_H -dungeon_h )//2
        maze =[[0 for j in range (maze_w )]for i in range (maze_h )]
        self.maze =maze

        #周りの壁
        for x in range (maze_w ):
            maze [0 ][x ]=1 
            maze [maze_h -1 ][x ]=1 
        for y in range (1 ,maze_h -1 ):
            maze [y ][0 ]=1 
            maze [y ][maze_w -1 ]=1 
        #中を何もない状態に
        for y in range (1 ,maze_h -1 ):
            for x in range (1 ,maze_w -1 ):
                maze [y ][x ]=0 
        #柱
        for y in range (2 ,maze_h -1 ,2 ):
            for x in range (2 ,maze_w -1 ,2 ):
                maze [y ][x ]=1 
        #柱から壁を作る
        for y in range (2 ,maze_h -1 ,2 ):
            for x in range (2 ,maze_w -1 ,2 ):
                dirs =[0 ,1 ,2 ,3 ]if x ==2 else [0 ,1 ,2 ]
                dirs =[d for d in dirs if 0 <y +YP [d ]<maze_h -1 and 0 <x +XP [d ]<maze_w -1 ]
                d =random .choice (dirs )
                maze [y +YP [d ]][x +XP [d ]]=1 
        braided_cells =self.braid_maze_dead_ends (maze )

        #迷路からダンジョンを生成
        for y in range (DUNGEON_H ):
            for x in range (DUNGEON_W ):
                self.dungeon [y ][x ]=9 
        #部屋と通路の配置
        for y in range (1 ,maze_h -1 ):
            for x in range (1 ,maze_w -1 ):
                dx =offset_x +x *cell +center 
                dy =offset_y +y *cell +center 
                if maze [y ][x ]==0 :
                    if rule_floor %10 ==0 :
                        bossfloor =80 
                    else :
                        bossfloor =0 
                    if (x ,y )not in braided_cells and random .randint (0 ,99 )<20 +bossfloor :
                        for ry in range (-center ,center +1 ):
                            for rx in range (-center ,center +1 ):
                                self.dungeon [dy +ry ][dx +rx ]=0 
                    else :#通路を作る
                        for ry in range (-hall_half ,hall_half +1 ):
                            for rx in range (-hall_half ,hall_half +1 ):
                                self.dungeon [dy +ry ][dx +rx ]=0 
                    if maze [y -1 ][x ]==0 :
                        for step in range (1 ,center +1 ):
                            for rx in range (-hall_half ,hall_half +1 ):
                                self.dungeon [dy -step ][dx +rx ]=0 
                    if maze [y +1 ][x ]==0 :
                        for step in range (1 ,center +1 ):
                            for rx in range (-hall_half ,hall_half +1 ):
                                self.dungeon [dy +step ][dx +rx ]=0 
                    if maze [y ][x -1 ]==0 :
                        for step in range (1 ,center +1 ):
                            for ry in range (-hall_half ,hall_half +1 ):
                                self.dungeon [dy +ry ][dx -step ]=0 
                    if maze [y ][x +1 ]==0 :
                        for step in range (1 ,center +1 ):
                            for ry in range (-hall_half ,hall_half +1 ):
                                self.dungeon [dy +ry ][dx +step ]=0 
        self.connect_floor_areas ()
        self.init_floor_variant_map()
        self.init_wall_variant_map()
        self.init_floor_flip_map()
        self.init_map_state()

    # ダンジョン・壁・イベント・主人公・ミニマップ・階層表示を描画する
    def draw_dungeon (self ,bg ,fnt ):
        bg .fill (BLACK )
        bg_rect =self.blit_scaled_bg (bg ,self.imgBtlBG ,0 ,0 ,False )
        self.dungeon_view_rect =bg_rect
        view_left =bg_rect [0 ]
        view_top =bg_rect [1 ]
        view_w =bg_rect [2 ]
        view_h =bg_rect [3 ]
        if self.map_seen is None :
            self.init_map_state ()
        new_seen =[]
        prev_clip =bg .get_clip ()
        bg .set_clip (pygame .Rect (view_left ,view_top ,view_w ,view_h ))
        tile =80 
        cols =view_w //tile +2 
        rows =view_h //tile +2 
        extra_wall_rows =1 
        start_x =-(cols //2 )
        start_y =-(rows //2 )
        offset_x =view_left +view_w //2 -tile //2 -(cols //2 )*tile 
        offset_y =view_top +view_h //2 -tile //2 -(rows //2 )*tile 
        for y in range (start_y ,start_y +rows +extra_wall_rows ):
            for x in range (start_x ,start_x +cols ): # 画面に表示される範囲のタイルをループ
                X =offset_x +(x -start_x )*tile 
                Y =offset_y +(y -start_y )*tile 
                dx =self.pl_x +x 
                dy =self.pl_y +y 
                wall_only =(y >=start_y +rows )
                if 0 <=dx <DUNGEON_W and 0 <=dy <DUNGEON_H :
                    tile_id =self.dungeon [dy ][dx ]
                    if not wall_only and tile_id not in (7 ,8 ,9 ,13 ,14 ,15 ):
                        if not self.map_seen [dy ][dx ]:
                            self.map_seen [dy ][dx ]=True
                            new_seen .append ((dx ,dy ))
                        if tile_id ==3 :
                            self.map_stairs .add ((dx ,dy ))
                    if not wall_only and tile_id ==7 and self.map_item_walls is not None:
                        self.map_item_walls.add((dx, dy))
                    if not wall_only and tile_id ==8 and self.map_event_walls is not None:
                        self.map_event_walls.add((dx, dy))
                    if not wall_only and tile_id ==13 and self.map_info_walls is not None:
                        self.map_info_walls.add((dx, dy))
                    if not wall_only and tile_id ==14 and self.map_check_walls is not None:
                        self.map_check_walls.add((dx, dy))
                    if not wall_only and tile_id ==15 and self.map_book_walls is not None:
                        self.map_book_walls.add((dx, dy))
                    if not wall_only and tile_id in (2, 10) and self.map_cocoons is not None:
                        self.map_cocoons.add((dx, dy))
                    if not wall_only and tile_id ==1 and self.map_tboxes is not None:
                        self.map_tboxes.add((dx, dy))
                    if not wall_only and tile_id ==4 and self.map_wboxes is not None:
                        self.map_wboxes.add((dx, dy))
                    if not wall_only and tile_id ==16 and self.map_cure_floors is not None:
                        self.map_cure_floors.add((dx, dy))
                    if not wall_only and tile_id ==17 and self.map_floor_warps is not None:
                        self.map_floor_warps.add((dx, dy))
                    if not wall_only and tile_id ==18 and self.map_iboxes is not None:
                        self.map_iboxes.add((dx, dy))
                    if not wall_only and tile_id in (0 ,1 ,2 ,3 ,4 ,5 ,6 ,10 ,11 ,12 ,16 ,17 ,18 ):
                        if tile_id in (0 ,1 ,2 ,4 ,10 ,11 ,12 ,16 ,17 ,18 ):
                            variant =self.floor_var_map [dy ][dx ]
                            if self.floor_flip_map [dy ][dx ]:
                                bg .blit (self.floor_variants_flipped [variant ],[X ,Y ])
                            else :
                                bg .blit (self.floor_variants [variant ],[X ,Y ])
                            overlay_tile =2 if tile_id ==10 else tile_id
                            if overlay_tile ==11 :
                                bg .blit (self.imgFairy ,[X ,Y ])
                            elif overlay_tile ==16 :
                                bg .blit (self.imgFloorCure ,[X ,Y ])
                            elif overlay_tile ==17 :
                                bg .blit (self.imgFloorWarp ,[X ,Y ])
                            elif overlay_tile ==18 :
                                bg .blit (self.imgIbox ,[X ,Y ])
                            elif overlay_tile ==12 :
                                if not wall_only and self.map_bosses is not None:
                                    self.map_bosses.add((dx, dy))
                                boss_map = self.get_boss_map_image()
                                bg .blit (boss_map ,[X ,Y -40 ])
                            elif overlay_tile !=0 :
                                bg .blit (self.imgFloor [overlay_tile ],[X ,Y ])
                        else :
                            if tile_id ==3 and self.is_stairs_locked ():
                                bg .blit (self.imgLockedStairs ,[X ,Y ])
                            else:
                                bg .blit (self.imgFloor [tile_id ],[X ,Y ])
                    if tile_id in (7 ,8 ,9 ,13 ,14 ,15 ):
                        wall_variant =self.wall_var_map [dy ][dx ]
                        if tile_id ==8 and self.wall_event:
                            bg .blit (self.wall_event ,[X ,Y -40 ])
                        elif tile_id ==14 and self.wall_check:
                            bg .blit (self.wall_check ,[X ,Y -40 ])
                        elif tile_id ==15 and self.wall_book:
                            bg .blit (self.wall_book ,[X ,Y -40 ])
                        else :
                            bg .blit (self.wall_variantsA [wall_variant ],[X ,Y -40 ])
                        if tile_id ==7 :
                            bg .blit (self.imgFloor [-1 ],[X ,Y ])
                        if tile_id ==13 :
                            bg .blit (self.imgWallInfo ,[X ,Y ])
                        if dy >=1 and self.dungeon [dy -1 ][dx ] in (7 ,8 ,9 ,13 ,14 ,15 ):
                            bg .blit (self.imgWall2 ,[X ,Y -80 ])
                if not wall_only and x ==0 and y ==0 :# 主人公キャラの表示
                    bg .blit (self.imgPlayer [self.pl_a ],[X ,Y -40 ])
        bg .set_clip (prev_clip )
        self.update_minimap_grid (new_seen )
        if self.idx ==100 :
            self.draw_minimap (bg ,bg_rect ,new_seen )
        floor_text =self.get_floor_display_text ()
        floor_x =view_left +60
        floor_y =view_top +view_h -40
        self.draw_text (bg ,floor_text ,floor_x ,floor_y ,fnt ,WHITE )
        if self.extra_stage ==0:
            fragment_status ="取得済" if self.truth_fragment_collected_current_floor else "未取得"
            fragment_text ="かけら：" +fragment_status
            fragment_x =floor_x +fnt .size (floor_text )[0 ]+18
            self.draw_text (bg ,fragment_text ,fragment_x ,floor_y ,fnt ,WHITE )
        if self.idx !=85 :
            self.draw_para (bg ,fnt ,bg_rect )# 主人公の能力を表示

    # 生成済みマップへ階段/ボス/宝箱/繭/壁イベント/妖精などを配置する
    def put_event (self ):
    # 階段かボスの配置
        self.event_wall_pos = None
        self.fairy_pos = None
        self.truth_fragment_collected_current_floor = self.floor in self.truth_fragment_floors
        fixed_item_wall_placed =False
        fixed_item_wall_front =None
        fixed_event_wall_front =None
        fixed_info_wall_front =None
        fixed_player_start =None
        rule_floor =self.floor
        if self.extra_stage >0 and self.fixed_floor_data:
            if self.extra_stage ==1:
                wx ,wy =self.fixed_floor_data ["floor_warp_pos"]
                self.dungeon [wy ][wx ]=17
            self.pl_x, self.pl_y =self.fixed_floor_data ["pl_start"]
            self.pl_d =1
            self.pl_a =5
            self.truth_fragment_collected_current_floor =True
            self.stair_prompted =False
            return
        if self.fixed_floor_data and self.floor == 1: # チュートリアルフロアの配置
            self.setup_tutorial_floor()
            self.pl_x, self.pl_y = self.fixed_floor_data["pl_start"]
            self.pl_d =1
            self.pl_a =5
            self.stair_prompted =False
            return
        is_boss_floor =rule_floor %10 ==0
        if self.fixed_floor_data and self.floor == 100: # 最終フロアの配置
            self.pl_x, self.pl_y = self.fixed_floor_data["pl_start"]
            fixed_player_start =(self.pl_x ,self.pl_y )
            item_wall_pos =self.parse_pos (self.fixed_floor_data.get ("item_wall_pos"))
            if item_wall_pos:
                wx ,wy =item_wall_pos
                if (0 <=wx <DUNGEON_W and 0 <=wy <DUNGEON_H -1 and
                    self.dungeon [wy ][wx ]==9 and self.dungeon [wy +1 ][wx ]==0 ):
                    self.dungeon [wy ][wx ]=7
                    fixed_item_wall_placed =True
                    fixed_item_wall_front =(wx ,wy +1 )
            event_wall_pos =self.parse_pos (self.fixed_floor_data.get ("event_wall_pos"))
            if event_wall_pos:
                wx ,wy =event_wall_pos
                if (0 <=wx <DUNGEON_W and 0 <=wy <DUNGEON_H -1 and
                    self.dungeon [wy ][wx ]==9 and self.dungeon [wy +1 ][wx ]==0 ):
                    self.dungeon [wy ][wx ]=8
                    self.event_wall_pos =(wx ,wy )
                    fixed_event_wall_front =(wx ,wy +1 )
            info_wall_pos =self.parse_pos (self.fixed_floor_data.get ("info_wall_pos"))
            if info_wall_pos:
                wx ,wy =info_wall_pos
                if (0 <=wx <DUNGEON_W and 0 <=wy <DUNGEON_H -1 and
                    self.dungeon [wy ][wx ]==9 and self.dungeon [wy +1 ][wx ]==0 ):
                    self.dungeon [wy ][wx ]=13
                    fixed_info_wall_front =(wx ,wy +1 )
        floor_cells =[
            (x ,y )
            for y in range (3 ,DUNGEON_H -3 )
            for x in range (3 ,DUNGEON_W -3 )
            if (self.dungeon [y ][x ]==0 and
                (x ,y )!=fixed_item_wall_front and
                (x ,y )!=fixed_event_wall_front and
                (x ,y )!=fixed_info_wall_front and
                (x ,y )!=fixed_player_start)
        ]
        random .shuffle (floor_cells )
        # ランダム化済み空き床リストから指定数の配置候補を取り出す
        def take_cells (count ):
            taken =floor_cells [:count ]
            del floor_cells [:count ]
            return taken
        has_boss_tile =any (12 in row for row in self.dungeon )
        if is_boss_floor and not has_boss_tile:
            boss_cells =take_cells (1 )
            if boss_cells:
                bx ,by =boss_cells [0 ]
                self.dungeon [by ][bx ]=12
                has_boss_tile =True
        if not has_boss_tile:
            stairs_cells =take_cells (1 )
            if stairs_cells:
                sx ,sy =stairs_cells [0 ]
                self.dungeon [sy ][sx ]=3
        t_box_num = 7 if is_boss_floor else 4 # 宝箱の配置
        for x, y in take_cells(t_box_num):
            self.dungeon[y][x] = 1
        w_box_num = 0 if rule_floor < 11 else 7 if is_boss_floor else 4 # 強化素材箱の配置
        for x ,y in take_cells (w_box_num ):
            self.dungeon [y ][x ]=4
        cocoon_target =16 if self.floor ==10 else 28 if is_boss_floor else 16
        cocoon_cells =take_cells (cocoon_target )
        for x ,y in cocoon_cells: # 繭の配置
            self.dungeon [y ][x ]=2
        if cocoon_cells and not self.truth_fragment_collected_current_floor: # 真実の繭の配置
            sx ,sy =random .choice (cocoon_cells )
            self.dungeon [sy ][sx ]=10
        if self.floor %10 ==9: # 回復床の配置
            for x ,y in take_cells (1 ):
                self.dungeon [y ][x ]=16
        if self.floor %10 ==1 and self.floor !=1: # ワープ記憶床の配置
            for x ,y in take_cells (1 ):
                self.dungeon [y ][x ]=17
        if self.floor %10 in (0 ,5 ): # ワープアイテム箱の配置
            for x ,y in take_cells (1 ):
                self.dungeon [y ][x ]=18
        if self.floor !=100:
            self.pl_x, self.pl_y = take_cells(1)[0] # プレイヤーの初期位置
        self.pl_d =1 
        self.pl_a =5 
        self.place_fairy_for_floor ()
        place_item_wall =self.floor in {7 ,17 ,27 ,37 ,47 ,57 ,67 ,77 ,87,
                                        15, 25, 35, 45, 55, 65, 75, 85,
                                        91, 92, 93, 95, 96, 97, 98, 99, 100} or self.floor in ITEM_WALL_WEAPON_SET
        if place_item_wall: # アイテム壁を配置
            if not (self.floor ==100 and fixed_item_wall_placed):
                wall_cells =[
                    (x ,y )
                    for y in range (DUNGEON_H -1 )
                    for x in range (DUNGEON_W )
                    if self.dungeon [y ][x ]==9 and self.dungeon [y +1 ][x ]==0
                ]
                if wall_cells:
                    wx ,wy =random .choice (wall_cells )
                    self.dungeon [wy ][wx ]=7
        place_event_wall =self.wall_event and self.floor %10 ==4 and self.floor !=94
        if place_event_wall: # 壁イベントを配置
            wall_cells = [
                (x, y)
                for y in range(DUNGEON_H - 1)
                for x in range(DUNGEON_W)
                if self.dungeon[y][x] == 9 and self.dungeon[y + 1][x] == 0
            ]
            if wall_cells:
                wx, wy = random.choice(wall_cells)
                self.dungeon[wy][wx] = 8
        place_info_wall = self.floor in INFO_TALK
        if place_info_wall: # 情報壁を配置
            wall_cells =[
                (x ,y )
                for y in range (DUNGEON_H -1 )
                for x in range (DUNGEON_W )
                if self.dungeon [y ][x ]==9 and self.dungeon [y +1 ][x ]==0
            ]
            if wall_cells:
                wx ,wy =random .choice (wall_cells )
                self.dungeon [wy ][wx ]=13
        if self.wall_book and self.floor in WALL_BOOK: # 本棚壁を配置
            wall_cells =[
                (x ,y )
                for y in range (DUNGEON_H -1 )
                for x in range (DUNGEON_W )
                if self.dungeon [y ][x ]==9 and self.dungeon [y +1 ][x ]==0
            ]
            if wall_cells:
                wx ,wy =random .choice (wall_cells )
                self.dungeon [wy ][wx ]=15
        if self.wall_check and self.floor in WALL_CHECK: # 調査壁を配置
            wall_cells =[
                (x ,y )
                for y in range (DUNGEON_H -1 )
                for x in range (DUNGEON_W )
                if self.dungeon [y ][x ]==9 and self.dungeon [y +1 ][x ]==0
            ]
            if wall_cells:
                wx ,wy =random .choice (wall_cells )
                self.dungeon [wy ][wx ]=14

    # フィールド入力を処理し、移動・接触イベント・メニュー起動を行う
    def move_player (self ,key ):
        if self.dungeon [self.pl_y ][self.pl_x ]==11 : # 妖精に載った
            self.start_fairy_upgrade_event ()
            return
        if self.dungeon [self.pl_y ][self.pl_x ]==17 :# ワープ記憶床に載った
            self.dungeon [self.pl_y ][self.pl_x ]=0
            self.floor_warp_floors .add (100 +self.extra_stage if self.extra_stage >0 else self.floor )
            self.init_item_event (kind ="floor_warp_learned",lines =["この場所への　行き方を　覚えた"])
            self.idx =131
            self.tmr =0
            return
        if self.dungeon [self.pl_y ][self.pl_x ]==18 :# ワープ箱に載った
            self.dungeon [self.pl_y ][self.pl_x ]=0
            self.treasure =11
            self.item_reward_count =1
            self.add_inventory_count ("tool_warp",1 )
            self.idx =120
            self.tmr =0
            return
        if self.dungeon [self.pl_y ][self.pl_x ]==1 :# 宝箱に載った
            self.dungeon [self.pl_y ][self.pl_x ]=0 
            self.treasure =random .choice ([0 ,0 ,1 ,1 ,2 ])
            self.item_reward_count =1
            if self.treasure ==0 :
                self.add_inventory_count ("potion",1 )
            if self.treasure ==1 :
                self.add_inventory_count ("blazegem",1 )
            if self.treasure ==2 :
                self.add_inventory_count ("guard",1 )
            if self.tutorial_enabled and self.floor ==1 :
                self.tutorial_progress ["room2_chest_opened"]=True
                self.update_tutorial_floor_state ()
            self.idx =120 
            self.tmr =0 
            return 
        if self.dungeon [self.pl_y ][self.pl_x ]==4 :# 強化素材箱に載った
            self.dungeon [self.pl_y ][self.pl_x ]=0 
            self.treasure =random .choice ([7 ,8 ,9 ])
            add_num = 3 if self.floor > 90 else 2 if self.floor > 60 else 1
            self.item_reward_count =add_num
            if self.treasure ==7 :
                self.tool_sword_polish +=add_num
            elif self.treasure ==8 :
                self.tool_shield_harden +=add_num
            else :
                self.tool_armor_patch +=add_num
            self.idx =120 
            self.tmr =0 
            return 
        if self.dungeon [self.pl_y ][self.pl_x ]==16 :# 回復床に載った
            self.dungeon [self.pl_y ][self.pl_x ]=0
            self.pl_life =self.pl_lifemax
            self.item_popup_text ="生命の　地底湖"
            self.se [2 ].play ()
            self.idx =120
            self.tmr =0
            return
        if self.dungeon [self.pl_y ][self.pl_x ]==2 :# 繭に載った
            pos =(self.pl_x ,self.pl_y )
            if self.tutorial_enabled and self.floor ==1 and pos ==self.tutorial_room4_item_pos:
                self.dungeon [self.pl_y ][self.pl_x ]=0 
                self.treasure =5
                self.item_reward_count =1
                self.add_inventory_count ("tool_magic_seed",1 )
                self.tutorial_progress ["room4_item_obtained"]=True
                self.update_tutorial_floor_state ()
                self.idx =120
                self.tmr =0
                return
            if self.tutorial_enabled and self.floor ==1 and pos ==self.tutorial_room5_enemy_pos:
                self.dungeon [self.pl_y ][self.pl_x ]=0
                self.truth_fragment_drop_battle =False
                self.tutorial_pending_battle ="room5"
                self.idx =200
                self.tmr =0
                return
            self.dungeon [self.pl_y ][self.pl_x ]=0 
            r =random .randint (0 ,99 )
            if r <35 :# 薬草
                self.treasure =random .choice ([3 ,3 ,3 ,3 ,3 ,4 ,4 ,4 ,4 ,4 ,5 ])
                self.item_reward_count =1
                if self.treasure ==3 :
                    self.add_inventory_count ("tool_food",self.item_reward_count )
                if self.treasure ==4 :
                    self.add_inventory_count ("tool_magic_water",self.item_reward_count )
                if self.treasure ==5 :
                    self.add_inventory_count ("tool_magic_seed",self.item_reward_count )
                self.idx =120 
                self.tmr =0 
            else :# 敵出現
                self.truth_fragment_drop_battle =False
                self.idx =200 
                self.tmr =0 
            return 
        if self.dungeon [self.pl_y ][self.pl_x ]==10 :# しんじつのかけら繭
            self.dungeon [self.pl_y ][self.pl_x ]=0
            self.truth_fragment_drop_battle =True
            if self.tutorial_enabled and self.floor ==1 and (self.pl_x ,self.pl_y )==self.tutorial_room3_truth_pos:
                self.tutorial_pending_battle ="room3"
                self.truth_fragment_drop_battle =self.floor not in self.truth_fragment_floors
            self.idx =200
            self.tmr =0
            return
        if key [K_m ]==1 :# メニュー
            self.menu_cmd =0
            self.idx =30 

        # 方向キーまたはWSADで上下左右に移動
        x =self.pl_x 
        y =self.pl_y 
        if self.input_up(key):
            self.pl_d =0 
            if self.dungeon [self.pl_y -1 ][self.pl_x ] not in (7 ,8 ,9 ,12 ,13 ,14 ,15 ):
                self.pl_y =self.pl_y -1 
        if self.input_down(key):
            self.pl_d =1 
            if self.dungeon [self.pl_y +1 ][self.pl_x ] not in (7 ,8 ,9 ,12 ,13 ,14 ,15 ):
                self.pl_y =self.pl_y +1 
        if self.input_left(key):
            self.pl_d =2 
            if self.dungeon [self.pl_y ][self.pl_x -1 ] not in (7 ,8 ,9 ,12 ,13 ,14 ,15 ):
                self.pl_x =self.pl_x -1 
        if self.input_right(key):
            self.pl_d =3 
            if self.dungeon [self.pl_y ][self.pl_x +1 ] not in (7 ,8 ,9 ,12 ,13 ,14 ,15 ):
                self.pl_x =self.pl_x +1 
        self.pl_a =self.pl_d *3 +2 
        if self.pl_x !=x or self.pl_y !=y :
            walk_cycle =[0 ,2 ,1 ,2 ]
            self.pl_a =self.pl_d *3 +walk_cycle [self.tmr %4 ]# 移動したら足踏みのアニメーション
            if self.try_catch_fairy ():
                return
            self.move_fairy_one_step ()
            self.try_catch_fairy ()

    # フォントを使って縁取り付き文字を描画する
    def draw_text (self ,bg ,txt ,x ,y ,fnt ,col ):
        sur =fnt .render (txt ,True ,BLACK )
        bg .blit (sur ,[x +1 ,y +2 ])
        sur =fnt .render (txt ,True ,col )
        bg .blit (sur ,[x ,y ])

    # 透明度付きサーフェスへ文字を描き、半透明テキストとして描画する
    def draw_text_alpha (self ,bg ,txt ,x ,y ,fnt ,col ,alpha ):
        shadow =fnt .render (txt ,True ,BLACK )
        shadow .set_alpha (alpha )
        bg .blit (shadow ,[x +1 ,y +2 ])
        text =fnt .render (txt ,True ,col )
        text .set_alpha (alpha )
        bg .blit (text ,[x ,y ])

    # 背景画像を画面に収まる倍率で中央描画し、描画領域を返す
    def blit_scaled_bg (self ,bg ,img ,off_x =0 ,off_y =0 ,draw =True ,alpha =None ):
        screen_w ,screen_h =bg .get_size ()
        key =(id (img ),screen_w ,screen_h )
        cached =self.bg_cache .get (key )
        if cached :
            scaled ,base_x ,base_y ,new_w ,new_h =cached
        else :
            img_w ,img_h =img .get_size ()
            scale =min (screen_w /img_w ,screen_h /img_h )
            new_w =max (1 ,int (img_w *scale ))
            new_h =max (1 ,int (img_h *scale ))
            scaled =pygame .transform .scale (img ,(new_w ,new_h ))
            base_x =(screen_w -new_w )//2 
            base_y =(screen_h -new_h )//2 
            self.bg_cache [key ]=(scaled ,base_x ,base_y ,new_w ,new_h )
        if draw :
            if alpha is None :
                bg .blit (scaled ,[base_x +off_x ,base_y +off_y ])
            else :
                temp =scaled .copy ()
                temp .set_alpha (alpha )
                bg .blit (temp ,[base_x +off_x ,base_y +off_y ])
        return (base_x +off_x ,base_y +off_y ,new_w ,new_h )

    # はじめから開始時のプレイヤー・所持品・マップ状態を初期化する
    def start_new_game (self ):
        self.floor =1
        self.extra_stage =0
        self.truth_fragment =0
        self.truth_fragment_floors = set()
        self.floor_warp_floors = {1}
        self.set_floor_assets_for_current_floor ()
        self.make_dungeon ()
        self.put_event ()
        self.pl_lifemax =300 
        self.pl_life =self.pl_lifemax 
        self.pl_str =100 
        self.pl_mag =0 
        self.pl_exp =0 
        self.pl_level =1 
        self.pl_magmax =1000
        self.potion =2 
        self.potion_lv =0
        self.blazegem =2 
        self.blazegem_lv =0
        self.guard =2 
        self.guard_lv =0
        self.truth_fragment_collected_current_floor = False
        self.wall_book_read_floors =set()
        self.heirloom_pendant =1
        self.empty_can =0
        self.tool_food =0
        self.tool_magic_water =0
        self.tool_magic_seed =0
        self.tool_growth =0
        self.tool_sword_polish =0
        self.tool_shield_harden =0
        self.tool_armor_patch =0
        self.tool_warp =0
        self.item_popup_text =""
        self.truth_fragment_drop_battle =False
        self.growth_essence_drop_battle =False
        self.reset_enemy_battle_params ()
        self.save_from_stair = False
        self.save_from_boss_talk = False
        self.save_from_ending_extra = False
        self.stair_save_slot = 0
        self.stair_choice_cmd = 0
        self.stair_prompted = False
        self.stair_choice_input_lock = False
        self.ending_save_choice_input_lock =False
        self.boss_talk_choice_cmd = 2
        self.boss_talk_choice_input_lock = False
        self.boss_transition_mode = False
        self.floor_transition_delta = 1
        self.floor_transition_target = None
        self.tool_growth_choice_active = False
        self.tool_growth_choice_cmd = 0
        self.tool_weapon_choice_active = False
        self.tool_weapon_choice_cmd = 0
        self.tool_weapon_choice_targets = []
        self.tool_weapon_choice_tool_id = ""
        self.tool_weapon_choice_prompt = ""
        self.tool_warp_choice_active =False
        self.tool_warp_choice_cmd =0
        self.tool_notice_text = ""
        self.tool_notice_timer = 0
        self.true_episode_heard = False
        self.show_thanks_after_recollection =False
        self.encountered_enemies = set()
        self.powup =1
        self.emy_powup =1
        self.powup_new_this_turn =False
        self.emy_powup_new_this_turn =False
        self.poison =0
        self.poison_new_this_turn =False
        self.pl_burn_turns =0
        self.auto_equip_attack_sword =False
        self.auto_equip_magic_staff =False
        self.auto_equip_bomb_cannon =False
        self.auto_equip_guard_shield =False
        self.auto_equip_potion_armor =False
        self.battle_auto_equip_used =False
        self.fairy_pos =None
        self.idx =100 
        self.tmr =0 
        self.pl_shield =[0 ,0 ,0 ]
        self.pl_armor =[0 ,0 ,0 ]
        self.pl_sword =[0 ,0 ,0 ]
        self.apply_equipped_slots()
        self.update_player_images ()
        self.move_bgm_path =self.path +"/sound/bgm_"+str ((self.floor -1) //10 )+".mp3"
        self.move_bgm_pos_ms =0 
        self.move_bgm_start_time =time .time ()
        self.unlock_music (os.path.basename (self.move_bgm_path ))
        pygame .mixer .music .load (self.move_bgm_path )
        pygame .mixer .music .play (-1 )

    # 指定セーブスロットからプレイヤー・所持品・マップ・進行状態を復元する
    def load_game_data (self ,slot_index ):
        with open (self.path +"/savedata/data{}.json".format (slot_index +1 ),"r")as f :
            loaddata =json .load (f )
            self.floor =loaddata ["floor"]
            self.extra_stage =loaddata ["extra_stage"]
            self.mode =loaddata ["mode"]
            if self.floor >0 :
                self.dungeon =loaddata ["dungeon"]
                self.pl_x =loaddata ["pl_x"]
                self.pl_y =loaddata ["pl_y"]
                self.pl_lifemax =loaddata ["pl_lifemax"]
                self.pl_life =loaddata ["pl_life"]
                self.pl_str =loaddata ["pl_str"]
                self.pl_mag =loaddata ["pl_mag"]
                self.pl_magmax =loaddata ["pl_magmax"]
                self.pl_exp =loaddata ["pl_exp"]
                self.pl_level =loaddata ["pl_level"]
                self.potion =min (99 ,loaddata ["potion"])
                self.potion_lv =min (self.get_fairy_upgrade_level_cap (),loaddata ["potion_lv"])
                self.blazegem =min (99 ,loaddata ["blazegem"])
                self.blazegem_lv =min (self.get_fairy_upgrade_level_cap (),loaddata ["blazegem_lv"])
                self.guard =min (99 ,loaddata ["guard"])
                self.guard_lv =min (self.get_fairy_upgrade_level_cap (),loaddata ["guard_lv"])
                self.truth_fragment =loaddata ["truth_fragment"]
                self.truth_fragment_floors =set (loaddata ["truth_fragment_floors"])
                self.floor_warp_floors =set (loaddata ["floor_warp_floors"])
                self.truth_fragment_collected_current_floor =bool (loaddata ["truth_fragment_collected_current_floor"])
                self.wall_book_read_floors =set (loaddata ["wall_book_read_floors"])
                self.heirloom_pendant =loaddata ["heirloom_pendant"]
                self.empty_can =loaddata ["empty_can"]
                self.tool_food =loaddata ["tool_food"]
                self.tool_magic_water =loaddata ["tool_magic_water"]
                self.tool_magic_seed =loaddata ["tool_magic_seed"]
                self.tool_growth =loaddata ["tool_growth"]
                self.tool_sword_polish =loaddata ["tool_sword_polish"]
                self.tool_shield_harden =loaddata ["tool_shield_harden"]
                self.tool_armor_patch =loaddata ["tool_armor_patch"]
                self.tool_warp =min (99 ,loaddata ["tool_warp"])
                self.bgm_volume_level =self.clamp_volume_level (loaddata ["bgm_volume_level"])
                self.se_volume_level =self.clamp_volume_level (loaddata ["se_volume_level"])
                self.auto_equip_attack_sword =bool (loaddata ["auto_equip_attack_sword"])
                self.auto_equip_magic_staff =bool (loaddata ["auto_equip_magic_staff"])
                self.auto_equip_bomb_cannon =bool (loaddata ["auto_equip_bomb_cannon"])
                self.auto_equip_guard_shield =bool (loaddata ["auto_equip_guard_shield"])
                self.auto_equip_potion_armor =bool (loaddata ["auto_equip_potion_armor"])
                self.item_popup_text =""
                self.truth_fragment_drop_battle =False
                self.growth_essence_drop_battle =False
                self.reset_enemy_battle_params ()
                self.battle_auto_equip_used =False
                self.powup =1
                self.emy_powup =1
                self.powup_new_this_turn =False
                self.emy_powup_new_this_turn =False
                self.poison =0
                self.poison_new_this_turn =False
                self.pl_burn_turns =0
                self.save_from_stair = False
                self.save_from_boss_talk = False
                self.save_from_ending_extra = False
                self.stair_save_slot = 0
                self.stair_choice_cmd = 0
                self.stair_prompted = False
                self.stair_choice_input_lock = False
                self.ending_save_choice_input_lock =False
                self.boss_talk_choice_cmd = 2
                self.boss_talk_choice_input_lock = False
                self.boss_transition_mode = False
                self.floor_transition_delta = 1
                self.floor_transition_target = None
                self.tool_growth_choice_active = False
                self.tool_growth_choice_cmd = 0
                self.tool_weapon_choice_active = False
                self.tool_weapon_choice_cmd = 0
                self.tool_weapon_choice_targets = []
                self.tool_weapon_choice_tool_id = ""
                self.tool_weapon_choice_prompt = ""
                self.tool_warp_choice_active =False
                self.tool_warp_choice_cmd =0
                self.tool_notice_text = ""
                self.tool_notice_timer = 0
                self.show_thanks_after_recollection =False
                self.pl_shield =loaddata ["shield"]
                self.pl_armor =loaddata ["armor"]
                self.pl_sword =loaddata ["sword"]
                self.apply_equipped_slots(
                    loaddata ["equip_shield"],
                    loaddata ["equip_armor"],
                    loaddata ["equip_sword"],
                )
                self.clamp_player_core_stats ()
                self.update_player_images ()
                self.true_episode_heard = bool(loaddata["true_episode_heard"])
                self.encountered_enemies = set(loaddata["encountered_enemies"])
                self.item_event_phase = 0
                self.item_choice = 0
                self.item_reward = None
                self.item_event_kind = ""
                self.item_talk_lines = []
                self.item_talk_index = 0
                self.item_talk_char_count = 0
                self.item_talk_last_tick = pygame.time.get_ticks()
                self.set_floor_assets_for_current_floor ()
                self.init_floor_variant_map ()
                self.init_map_state ()
                self.fixed_floor_data = self.load_fixed_floor_data (self.floor )
                if self.floor ==1 and self.fixed_floor_data:
                    self.setup_tutorial_floor (loaddata ["tutorial_progress"])
                else:
                    self.reset_tutorial_runtime ()
                self.fairy_pos =self.find_fairy_position ()
                self.move_bgm_path =self.path +"/sound/bgm_"+str ((self.floor-1) //10 )+".mp3"
                self.move_bgm_pos_ms =0 
                self.move_bgm_start_time =time .time ()
                self.unlock_music (os.path.basename (self.move_bgm_path ))
                pygame .mixer .music .load (self.move_bgm_path )
                pygame .mixer .music .play (-1 )
                self.apply_audio_volumes ()
                surf =pygame .display .get_surface ()
                if surf :
                    screen_w ,screen_h =surf .get_size ()
                    img_w ,img_h =self.imgBtlBG .get_size ()
                    scale =min (screen_w /img_w ,screen_h /img_h )
                    bg_w =max (1 ,int (img_w *scale ))
                    bg_h =max (1 ,int (img_h *scale ))
                    bg_left =(screen_w -bg_w )//2 
                    bg_top =(screen_h -bg_h )//2 
                    self.floor_title_pos =(bg_left +bg_w //2 -42 ,bg_top +int (bg_h *0.4 ))
                else :
                    self.floor_title_pos =None
                self.floor_title_active = True
                self.idx =110
                self.tmr =6

    # 現在のゲーム状態をJSON保存可能なdictへまとめる
    def make_current_save_data(self):
        return {
            "floor": self.floor,
            "extra_stage": self.extra_stage,
            "mode": self.mode,
            "pl_lifemax": self.pl_lifemax,
            "pl_life": self.pl_life,
            "pl_mag": self.pl_mag,
            "pl_magmax": self.pl_magmax,
            "pl_str": self.pl_str,
            "pl_exp": self.pl_exp,
            "pl_level": self.pl_level,
            "potion": self.potion,
            "potion_lv": self.potion_lv,
            "blazegem": self.blazegem,
            "blazegem_lv": self.blazegem_lv,
            "guard": self.guard,
            "guard_lv": self.guard_lv,
            "truth_fragment": self.truth_fragment,
            "truth_fragment_floors": sorted (self.truth_fragment_floors),
            "floor_warp_floors": sorted (self.floor_warp_floors),
            "truth_fragment_collected_current_floor": self.truth_fragment_collected_current_floor,
            "wall_book_read_floors": sorted (self.wall_book_read_floors),
            "heirloom_pendant": self.heirloom_pendant,
            "empty_can": self.empty_can,
            "tool_food": self.tool_food,
            "tool_magic_water": self.tool_magic_water,
            "tool_magic_seed": self.tool_magic_seed,
            "tool_growth": self.tool_growth,
            "tool_sword_polish": self.tool_sword_polish,
            "tool_shield_harden": self.tool_shield_harden,
            "tool_armor_patch": self.tool_armor_patch,
            "tool_warp": self.tool_warp,
            "bgm_volume_level": self.bgm_volume_level,
            "se_volume_level": self.se_volume_level,
            "auto_equip_attack_sword": self.auto_equip_attack_sword,
            "auto_equip_magic_staff": self.auto_equip_magic_staff,
            "auto_equip_bomb_cannon": self.auto_equip_bomb_cannon,
            "auto_equip_guard_shield": self.auto_equip_guard_shield,
            "auto_equip_potion_armor": self.auto_equip_potion_armor,
            "shield": self.pl_shield,
            "armor": self.pl_armor,
            "sword": self.pl_sword,
            "equip_shield": self.eq_shield,
            "equip_armor": self.eq_armor,
            "equip_sword": self.eq_sword,
            "dungeon": self.dungeon,
            "pl_x": self.pl_x,
            "pl_y": self.pl_y,
            "true_episode_heard": self.true_episode_heard,
            "encountered_enemies": sorted(self.encountered_enemies),
            "tutorial_progress": self.tutorial_save_data(),
        }

    # プロローグ終了後に新規ゲームを開始し、地下階表示演出へ遷移する
    def start_game_after_prologue(self):
        self.start_new_game()
        bg_rect =self.blit_scaled_bg (pygame .display .get_surface (),self.imgBtlBG ,0 ,0 ,False )
        bg_left ,bg_top ,bg_w ,bg_h =bg_rect
        self.floor_title_active = True
        self.floor_title_pos = (bg_left +bg_w //2 -42 ,bg_top +int (bg_h *0.4 ))
        self.idx =110
        self.tmr =6

    # プロローグ/エピローグの文章スクロール、スキップ、終端フェードを共通描画する
    def draw_story_scroll(self, bg, fnt, key, lines, line_duration, fade_in, end_hold, end_fade, lock_attr=None, complete_callback=None):
        line_height =32
        total_duration =len (lines )*line_duration

        if self.input_down(key):
            if complete_callback:
                complete_callback()
            return True

        line_index =self.tmr //line_duration
        phase =self.tmr %line_duration
        if lock_attr and getattr(self, lock_attr, False):
            if not (key [K_RETURN ]or self.input_right(key)or key [K_z ]):
                setattr(self, lock_attr, False)
        else:
            if key [K_RETURN ]or self.input_right(key)or key [K_z ]:
                if line_index <len (lines )and phase <fade_in:
                    self.tmr =line_index *line_duration +fade_in
                    phase =fade_in

        bg .fill (BLACK )
        bg_rect =self.blit_scaled_bg (bg ,self.imgBtlBG ,0 ,0 ,False )
        bg_left ,bg_top ,bg_w ,bg_h =bg_rect
        text_x =bg_left +int (bg_w *0.1 )
        start_y =bg_top +90
        text_bottom =bg_top +int (bg_h *0.8 )
        max_lines =max (1 ,(text_bottom -start_y )//line_height +1 )
        skip_label ="[S]/[Down] Skip"
        skip_x =bg_left +bg_w -int (bg_w *0.1 )-fnt .size (skip_label )[0 ]
        self.draw_text (bg ,skip_label ,skip_x ,bg_top +40 ,fnt ,WHITE )

        if self.tmr >=total_duration:
            end_phase =self.tmr -total_duration
            if end_phase >=end_hold +end_fade:
                if complete_callback:
                    complete_callback()
                return True
            if end_phase <end_hold:
                alpha =255
            else:
                alpha =int (255 *(1 -(end_phase -end_hold )/end_fade ))
            visible_start =max (0 ,len (lines )-max_lines )
            for i in range (visible_start ,len (lines )):
                txt =lines [i ]
                if txt:
                    y =start_y +(i -visible_start )*line_height
                    self.draw_text_alpha (bg ,txt ,text_x ,y ,fnt ,WHITE ,alpha )
            return False

        visible_start =max (0 ,line_index -(max_lines -1 ))
        for i in range (visible_start ,min (line_index ,len (lines ))):
            txt =lines [i ]
            if txt:
                y =start_y +(i -visible_start )*line_height
                self.draw_text (bg ,txt ,text_x ,y ,fnt ,WHITE )
        alpha =int (255 *phase /fade_in )if phase <fade_in else 255
        if line_index <len (lines ):
            txt =lines [line_index ]
            if txt:
                y =start_y +(line_index -visible_start )*line_height
                self.draw_text_alpha (bg ,txt ,text_x ,y ,fnt ,WHITE ,alpha )
        return False

    # 新規開始時のプロローグを描画し、終了後にゲーム開始へ進める
    def draw_prologue (self ,bg ,fnt ,key ):
        self.draw_story_scroll (
            bg ,
            fnt ,
            key ,
            self.prologue_lines ,
            line_duration =20 ,
            fade_in =15 ,
            end_hold =30 ,
            end_fade =60 ,
            lock_attr ="prologue_input_lock",
            complete_callback =self.start_game_after_prologue
        )

    # 記録メニューからのプロローグ再生を終了し、記録メニューへ戻す
    def finish_prologue_replay(self):
        self.prologue_input_lock =True
        self.zukan_accept_lock =True
        self.zukan_back_lock =True
        self.idx =31
        self.tmr =0

    # 記録メニュー用のプロローグ再生を描画し、終了後に元メニューへ戻す
    def draw_prologue_replay(self, bg, fnt, key):
        self.draw_story_scroll(
            bg,
            fnt,
            key,
            self.prologue_lines,
            line_duration=20,
            fade_in=15,
            end_hold=20,
            end_fade=40,
            lock_attr="prologue_input_lock",
            complete_callback=self.finish_prologue_replay,
        )

    # 真エンド用エピローグを描画し、終了したかを返す
    def draw_epilogue (self ,bg ,fnt ,key ):
        return self.draw_story_scroll (
            bg ,
            fnt ,
            key ,
            EPILOGUE_LINES ,
            line_duration =15 ,
            fade_in =13 ,
            end_hold =30 ,
            end_fade =30
        )

    # ゲームで使用するピクセルフォントを指定サイズで読み込む
    def get_font (self ,size ):
        font_path =os .path .join (self.path ,"fonts","PixelMplus12-Regular.ttf")
        return pygame .font .Font (font_path ,size )

    # プレイヤーの消費アイテム数・生命・攻撃・魔力・装備情報を表示する
    def draw_para (self ,bg ,fnt ,view_rect =None ):
        panel =BATTLE_UI_LAYOUT ["player_panel"]
        if view_rect :
            view_left ,view_top ,view_w ,view_h =view_rect
        else :
            view_left =0 
            view_top =0 
            view_w ,view_h =bg .get_size ()
        X =view_left +panel ["x_offset"]
        W =panel ["width"]
        H =panel ["height"]
        Y =view_top +panel ["top_margin"]
        win =pygame .Surface ((W ,H ),pygame .SRCALPHA )
        win .fill ((0 ,0 ,0 ,100 ))
        bg .blit (win ,[X ,Y ])

        self.draw_text (bg ,f"傷薬: {self.potion}",X +10 ,Y +8 ,fnt ,WHITE )
        self.draw_text (bg ,f"爆弾: {self.blazegem}",X +110 ,Y +8 ,fnt ,WHITE )
        self.draw_text (bg ,f"守護: {self.guard}",X +210 ,Y +8 ,fnt ,WHITE )

        col =WHITE 
        if self.pl_life <int (self.pl_lifemax /5 )and self.tmr %2 ==0 :col =RED 
        self.draw_text (bg ,f"生命　{self.pl_life}/{self.pl_lifemax}",X +10 ,Y +40 ,fnt ,col )
        self.draw_text (bg ,f"攻撃　{self.pl_str}",X +10 ,Y +65 ,fnt ,WHITE )
        self.draw_text (bg ,f"魔力　{self.pl_mag}/{self.pl_magmax}",X +10 ,Y +90 ,fnt ,WHITE )
        self.draw_text (bg ,f"レベル　{self.pl_level}　　経験　{self.pl_exp}/{(self.pl_lifemax -250 )*20}",X +10 ,Y +115 ,fnt ,WHITE )

        self.draw_text (bg ,self.get_equipped_weapon_text ("shield","盾"),X +175 ,Y +40 ,fnt ,WHITE )
        self.draw_text (bg ,self.get_equipped_weapon_text ("armor","鎧"),X +175 ,Y +65 ,fnt ,WHITE )
        self.draw_text (bg ,self.get_equipped_weapon_text ("sword","剣"),X +175 ,Y +90 ,fnt ,WHITE )

    # エンディング回想中に制作クレジットをパラメータ枠風に表示する
    def draw_recollection_credits (self ,bg ,fnt ,view_rect =None ):
        panel =BATTLE_UI_LAYOUT ["player_panel"]
        if view_rect :
            view_left ,view_top ,view_w ,view_h =view_rect
        else :
            view_left =0
            view_top =0
            view_w ,view_h =bg .get_size ()
        X =view_left +panel ["x_offset"]
        W =panel ["width"]
        line_h =24
        H =max (panel ["height"],line_h *len (END_ROLL )+26 )
        Y =view_top +panel ["top_margin"]
        win =pygame .Surface ((W ,H ),pygame .SRCALPHA )
        win .fill ((0 ,0 ,0 ,100 ))
        bg .blit (win ,[X ,Y ])
        self.draw_text (bg ,"CREDIT",X +10 ,Y +8 ,fnt ,WHITE )
        for i ,line in enumerate (END_ROLL ):
            self.draw_text (bg ,line ,X +10 ,Y +30 +i *line_h ,fnt ,WHITE )

    # 視界に入った床や特殊タイルをミニマップ記録へ追加する
    def update_minimap_grid (self ,new_seen ):
        if self.map_grid_surface is None or self.map_grid_surface.get_size ()!=(DUNGEON_W ,DUNGEON_H ):
            self.map_grid_surface = pygame.Surface((DUNGEON_W, DUNGEON_H), pygame.SRCALPHA)
            self.map_grid_surface.fill((0, 0, 0, 120))
            for y in range (DUNGEON_H ):
                row =self.map_seen [y ]
                for x in range (DUNGEON_W ):
                    if row [x ]and self.dungeon [y ][x ] not in (7 ,8 ,9 ,13 ,14 ,15 ) :
                        self.map_grid_surface.set_at((x, y), (140, 140, 140, 160))
        if new_seen :
            for x ,y in new_seen :
                self.map_grid_surface.set_at((x, y), (140, 140, 140, 160))

    # 発見済み地形と階段・壁・箱・繭・妖精などのミニマップアイコンを描画する
    def draw_minimap (self ,bg ,view_rect ,new_seen ):
        view_left ,view_top ,view_w ,view_h =view_rect
        margin =20
        max_w =int (view_w *0.3 )
        max_h =int (view_h *0.3 )
        scale =min (max_w /DUNGEON_W ,max_h /DUNGEON_H )
        map_w =max (1 ,int (DUNGEON_W *scale ))
        map_h =max (1 ,int (DUNGEON_H *scale ))
        self.update_minimap_grid (new_seen )
        if self.map_surface is None or self.map_surface_size !=(map_w ,map_h )or self.map_surface_scale !=scale :
            self.map_surface =pygame .Surface ((map_w ,map_h ),pygame .SRCALPHA )
            self.map_surface_scale =scale
            self.map_surface_size =(map_w ,map_h )
        self.map_surface =pygame .transform .scale (self.map_grid_surface ,(map_w ,map_h ))
        map_x =view_left +view_w -margin -map_w
        map_y =view_top +view_h -margin -map_h
        bg .blit (self.map_surface ,[map_x ,map_y ])
        marker =max (3 ,int (scale )+1 )
        for sx ,sy in self.map_stairs :
            mx =int (sx *scale )
            my =int (sy *scale )
            bg .fill ((255 ,255 ,255 ,200 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for bx ,by in self.map_bosses :
            mx =int (bx *scale )
            my =int (by *scale )
            bg .fill ((255 ,255 ,255 ,200 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_item_walls :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==7 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((205 ,120 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_event_walls :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==8 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((80 ,255 ,80 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_check_walls :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==14 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((80 ,255 ,80 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_info_walls :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==13 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((205 ,120 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_book_walls :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==15 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((80 ,255 ,80 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for cx ,cy in self.map_cocoons :
            if 0 <=cy <len (self.dungeon )and 0 <=cx <len (self.dungeon [cy ])and self.dungeon [cy ][cx ] in (2 ,10 ):
                mx =int (cx *scale )
                my =int (cy *scale )
                bg .fill ((255 ,50 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for tx ,ty in self.map_tboxes :
            if 0 <=ty <len (self.dungeon )and 0 <=tx <len (self.dungeon [ty ])and self.dungeon [ty ][tx ]==1 :
                mx =int (tx *scale )
                my =int (ty *scale )
                bg .fill ((220 ,220 ,0 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_wboxes :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==4 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((220 ,220 ,0 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for cx ,cy in self.map_cure_floors :
            if 0 <=cy <len (self.dungeon )and 0 <=cx <len (self.dungeon [cy ])and self.dungeon [cy ][cx ]==16 :
                mx =int (cx *scale )
                my =int (cy *scale )
                bg .fill ((0 ,192 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for wx ,wy in self.map_floor_warps :
            if 0 <=wy <len (self.dungeon )and 0 <=wx <len (self.dungeon [wy ])and self.dungeon [wy ][wx ]==17 :
                mx =int (wx *scale )
                my =int (wy *scale )
                bg .fill ((0 ,192 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        for ix ,iy in self.map_iboxes :
            if 0 <=iy <len (self.dungeon )and 0 <=ix <len (self.dungeon [iy ])and self.dungeon [iy ][ix ]==18 :
                mx =int (ix *scale )
                my =int (iy *scale )
                bg .fill ((220 ,220 ,0 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        if self.fairy_pos :
            fx ,fy =self.fairy_pos
            mx =int (fx *scale )
            my =int (fy *scale )
            bg .fill ((0 ,192 ,255 ,220 ),[map_x +mx ,map_y +my ,marker ,marker ])
        px =int (self.pl_x *scale )
        py =int (self.pl_y *scale )
        bg .fill ((200 ,0 ,0 ,220 ),[map_x +px ,map_y +py ,marker ,marker ])


    # 戦闘前に保存した再生位置からフィールドBGMを再開する
    def resume_dungeon_bgm(self):
        if self.move_bgm_path :
            self.move_bgm_pos_ms =self.normalize_bgm_pos_ms (self.move_bgm_path ,self.move_bgm_pos_ms )
            requested_sec =self.move_bgm_pos_ms /1000.0
            self.unlock_music (os.path.basename (self.move_bgm_path ))
            pygame .mixer .music .load (self.move_bgm_path )
            try:
                pygame .mixer .music .play (-1 ,requested_sec )
                self.move_bgm_start_time =time .time ()-requested_sec
            except pygame.error:
                pygame .mixer .music .play (-1 )
                self.move_bgm_pos_ms =0
                self.move_bgm_start_time =time .time ()
        else :
            bgm_path =self.path +"/sound/bgm_"+str ((self.floor -1) //10 )+".mp3"
            self.unlock_music (os.path.basename (bgm_path ))
            pygame .mixer .music .load (bgm_path)
            pygame .mixer .music .play (-1 )

    # TRUE_EPISODE後の記憶回想へ入り、フィールドBGM位置を保存して停止する
    def start_true_episode_memory_scene(self):
        if self.move_bgm_path and pygame .mixer .music .get_busy ():
            now =time .time ()
            self.move_bgm_pos_ms =self.normalize_bgm_pos_ms (self.move_bgm_path ,int ((now -self.move_bgm_start_time )*1000 ))
            self.move_bgm_start_time =now -self.move_bgm_pos_ms /1000.0
        pygame .mixer .music .stop ()
        self.idx =134
        self.tmr =0

    # 黒背景の中央に指定テキストをフェードイン、表示、フェードアウトで順番に描画する
    def draw_center_text_sequence(self, bg, fnt, texts, next_idx, resume_bgm=False):
        bg .fill (BLACK )
        fade_in =10
        hold =40
        fade_out =10
        cycle =fade_in +hold +fade_out
        text_index =(self.tmr -1 )//cycle
        if text_index >=len (texts ):
            if resume_bgm:
                self.resume_dungeon_bgm ()
            self.idx =next_idx
            self.tmr =0
            return
        frame =(self.tmr -1 )%cycle +1
        if frame <=fade_in:
            alpha =int (255 *frame /fade_in )
        elif frame <=fade_in +hold:
            alpha =255
        else:
            alpha =int (255 *(cycle -frame )/fade_out )
        parts =texts [text_index ].split ("\n")
        line_h =fnt .get_height ()+10
        total_h =line_h *len (parts )
        screen_w ,screen_h =bg .get_size ()
        y =screen_h //2 -total_h //2
        for i ,part in enumerate (parts ):
            x =screen_w //2 -fnt .size (part )[0 ]//2
            self.draw_text_alpha (bg ,part ,x ,y +i *line_h ,fnt ,WHITE ,alpha )

    # TRUE_EPISODE後の記憶テキストを表示し、終了後にフィールドBGMを再開してダンジョンへ戻す
    def draw_true_episode_memory_scene(self, bg, fnt):
        self.draw_center_text_sequence (bg ,fnt ,TRUE_EPISODE_MEMORY_TEXTS ,100 ,resume_bgm =True )

    # エピローグ後の感謝メッセージを表示し、終了後にExtraセーブ確認へ進める
    def draw_epilogue_thanks_scene(self, bg, fnt):
        self.draw_center_text_sequence (bg ,fnt ,EPILOGUE_THANKS_TEXTS ,89 )


    # 通常戦の敵種・レベル・画像・能力値を現在階に応じて初期化する
    def init_battle (self ):
        rule_floor =self.floor
        enemy_candidates =list (EMY_APPEAR [rule_floor ] )
        if self.truth_fragment_drop_battle:
            enemy_candidates =[enemy_id for enemy_id in enemy_candidates if enemy_id !=6 ]
        self.emy_typ =random .choice (enemy_candidates )
        self.emy_lev =random .randint (1 ,rule_floor )
        self.encountered_enemies.add(self.emy_typ)
        self.imgEnemy =pygame .image .load (self.path +"/image/enemy/enemy"+str (self.emy_typ )+"_"+str ((rule_floor -1 )//30 )+".png")
        self.emy_name =EMY_NAME [self.emy_typ ]
        emy_life_data =EMY_LIFE_BY_MODE [self.mode ]
        emy_str_data =EMY_STR_BY_MODE [self.mode ]
        tier =(rule_floor -1 )//10
        base =max (1 ,int (2.4 *emy_life_data [self.emy_typ ]-100 ))
        floor_mul =1.0 +{"normal":0.17 ,"hard":0.23 }[self.mode ]*tier
        level_mul =1.0 +{"normal":0.13 ,"hard":0.15 }[self.mode ] *(self.emy_lev -1 )/99
        level_add =(self.emy_lev -1 )*10
        self.emy_lifemax =int (base *floor_mul *level_mul +level_add +tier*45 )
        self.emy_life =self.emy_lifemax 
        str_base =max (1 ,int (emy_str_data [self.emy_typ ]))
        str_level_add =(self.emy_lev -1 )
        self.emy_str =int (str_base *floor_mul *level_mul +str_level_add +tier*15)
        screen =pygame .display .get_surface ()
        screen_w ,screen_h =screen .get_size ()
        self.emy_x =screen_w //2 -self.imgEnemy .get_width ()//2 
        self.emy_y =1.45*screen_h //2 -self.imgEnemy .get_height () 


    # ボス戦の敵ID・画像・名前・能力値を現在階と形態に応じて初期化する
    def init_bossbattle (self ):
        boss_floor = self.floor
        self.emy_lev =1
        if self.extra_stage >0:
            self.emy_typ =120 +self.extra_stage%3
            self.emy_lev =1 +(self.extra_stage -1 )//3
        else:
            self.emy_typ =109 +int (boss_floor //10 ) +self.change
        self.encountered_enemies.add(self.emy_typ)
        self.boss_image_path =""
        self.load_current_boss_image ()
        self.emy_name =EMY_NAME [self.emy_typ ]
        emy_life_data =EMY_LIFE_BY_MODE [self.mode ]
        emy_str_data =EMY_STR_BY_MODE [self.mode ]
        stat_mul =1.0
        if self.extra_stage >0:
            stat_mul +=0.05 *((self.extra_stage -1 )//3 )
        self.emy_lifemax =int (emy_life_data [self.emy_typ ]*stat_mul )
        self.emy_life =self.emy_lifemax 
        self.emy_str =int (emy_str_data [self.emy_typ ]*stat_mul )

    # 指定フロアのitemWall報酬として武具セットを所定レベルで付与する
    def grant_weapon_set_for_floor (self ,floor ):
        level ,trap_ids =ITEM_WALL_WEAPON_SET [floor ]
        for trap_id in trap_ids :
            slot =trap_id //3
            if trap_id %3 ==0 :
                self.pl_shield [slot ]=max (self.pl_shield [slot ],level )
            elif trap_id %3 ==1 :
                self.pl_armor [slot ]=max (self.pl_armor [slot ],level )
            else :
                self.pl_sword [slot ]=max (self.pl_sword [slot ],level )
        self.update_player_images ()

    # 指定フロアのitemWallで配布される武具セットを全て所持済みか判定する
    def has_weapon_set_for_floor (self ,floor ):
        _ ,trap_ids =ITEM_WALL_WEAPON_SET [floor ]
        for trap_id in trap_ids :
            slot =trap_id //3
            if trap_id %3 ==0 and self.pl_shield [slot ]<=0 :
                return False
            if trap_id %3 ==1 and self.pl_armor [slot ]<=0 :
                return False
            if trap_id %3 ==2 and self.pl_sword [slot ]<=0 :
                return False
        return True

    # 現在値と最大値に応じた横長ゲージを描画する
    def draw_bar (self ,bg ,x ,y ,w ,h ,val ,ma ):
        pygame .draw .rect (bg ,WHITE ,[x -2 ,y -2 ,w +4 ,h +4 ])
        pygame .draw .rect (bg ,BLACK ,[x ,y ,w ,h ])
        if val >0 :
            pygame .draw .rect (bg , SILVER, [x ,y ,w *val /ma ,h ])

    # 戦闘背景・敵画像・敵/プレイヤー状態・メッセージ欄を描画する
    def draw_battle (self ,bg ,fnt ):
        panel =BATTLE_UI_LAYOUT ["player_panel"]
        status_layout =BATTLE_UI_LAYOUT ["status"]
        enemy_layout =BATTLE_UI_LAYOUT ["enemy"]
        msg_layout =BATTLE_UI_LAYOUT ["message_window"]
        bx =0 ;by =0 
        if self.dmg_eff >1 :
            self.dmg_eff =self.dmg_eff -1 
            bx =random .randint (-20 ,20 )
            by =random .randint (-10 ,10 )
        elif self.dmg_eff ==1 :
            bg.fill(BLACK)
            self.dmg_eff =self.dmg_eff -1 
        bg_rect =self.blit_scaled_bg (bg ,self.imgBtlBG ,bx ,by )
        self.btl_bg_rect =bg_rect
        bg_left =bg_rect [0 ]
        bg_top =bg_rect [1 ]
        bg_w =bg_rect [2 ]
        bg_h =bg_rect [3 ]
        enemy_name_y =bg_top +bg_h -enemy_layout ["name_bottom_offset"]
        enemy_bar_y =enemy_name_y +enemy_layout ["bar_y_offset"]
        enemy_state_y =enemy_name_y +enemy_layout ["state_y_offset"]
        W =msg_layout ["width"]
        H =msg_layout ["height"]
        msg_x =bg_left +bg_w -msg_layout ["right_margin"]-W
        msg_y =bg_top +msg_layout ["top_margin"]
        win =pygame .Surface ((W ,H ),pygame .SRCALPHA )
        win .fill ((0 ,0 ,0 ,100 ))
        bg .blit (win ,[msg_x ,msg_y ])
        if self.emy_typ >=110 :
            self.load_current_boss_image ()
        if self.emy_life >0 and self.emy_blink %2 ==0 :
            bg .blit (self.imgEnemy ,[self.emy_x ,self.emy_y +self.emy_step])
        enemy_state_entries =[]
        if self.burn_turns >0 :
            enemy_state_entries .append ((f"火傷 {'・'*self.burn_turns}",RED ))
        if self.emy_powup >1 :
            enemy_state_entries .append (("力↑",RED ))
        if self.emy_defence :
            enemy_state_entries .append (("ぼうぎょ",LBLUE ))
        if self.emy_poison >0 :
            enemy_state_entries .append ((f"毒 {'・'*self.emy_poison}",GOLD ))
        if self.emy_typ ==118 or self.emy_typ ==122 :
            if self.boss_mode == "fire":
                enemy_state_entries .append (("状態：炎",RED ))
            elif self.boss_mode == "ice":
                enemy_state_entries .append (("状態：氷",LBLUE ))
        if self.emy_typ ==116 or self.emy_typ ==120 :
            magia_color =RED if self.madoka >=1000 else WHITE
            enemy_state_entries .insert (0 ,("マギア : "+str (self.madoka )+"/1000",magia_color ))
        enemy_state_line_h =fnt .get_height ()+2
        enemy_panel_x =bg_left +panel ["x_offset"]
        enemy_panel_y =enemy_name_y -10
        enemy_panel_w =panel ["width"]
        enemy_panel_h =max (
            90 ,
            enemy_state_y -enemy_panel_y +enemy_state_line_h *max (1 ,len (enemy_state_entries ))+10
        )
        enemy_panel =pygame .Surface ((enemy_panel_w ,enemy_panel_h ),pygame .SRCALPHA )
        enemy_panel .fill ((0 ,0 ,0 ,100 ))
        bg .blit (enemy_panel ,[enemy_panel_x ,enemy_panel_y ])
        for i ,(state_txt ,state_col )in enumerate (enemy_state_entries ):
            self.draw_text (bg ,state_txt ,bg_left +enemy_layout ["label_x_offset"],enemy_state_y +i *enemy_state_line_h ,fnt ,state_col )
        self.draw_bar (bg ,bg_left +enemy_layout ["bar_x_offset"],enemy_bar_y ,enemy_layout ["bar_width"],enemy_layout ["bar_height"],self.emy_life ,self.emy_lifemax )
        if self.emy_blink >0 :
            self.emy_blink =self.emy_blink -1 
        para_x =bg_left +panel ["x_offset"]
        status_y =bg_top +panel ["top_margin"]+panel ["height"]+status_layout ["y_gap_from_panel"]
        status_x =para_x +status_layout ["x_offset_from_panel"]
        status_line_h =fnt .get_height ()+status_layout ["line_gap"]
        status_entries =[]
        if self.guard_remain >0 :
            status_entries .append ((f"守護 {'・'*self.guard_remain}",GREEN ))
        if self.poison >0 :
            status_entries .append ((f"毒 {'・'*self.poison}",GOLD ))
        if self.pl_burn_turns >0 :
            status_entries .append ((f"火傷 {'・'*self.pl_burn_turns}",RED ))
        if self.powup >1 :
            status_entries .append (("力↑",RED ))
        for i ,(status_txt ,status_col )in enumerate (status_entries ):
            self.draw_text (bg ,status_txt ,status_x ,status_y +i *status_line_h ,fnt ,status_col )
        for i in range (10 ):# 戦闘メッセージの表示
            self.draw_text (bg ,self.message [i ],msg_x +msg_layout ["text_x_margin"],msg_y +msg_layout ["text_y_margin"]+i *msg_layout ["line_height"],fnt ,WHITE )
        if self.boss ==0 :
            self.draw_text (bg ,f"{self.emy_name}  Lv.{self.emy_lev}",bg_left +enemy_layout ["label_x_offset"],enemy_name_y ,fnt ,WHITE )
        else :
            self.draw_text (bg ,f"{self.emy_name}",bg_left +enemy_layout ["label_x_offset"],enemy_name_y ,fnt ,WHITE )
        if self.idx !=85 :
            self.draw_para (bg ,fnt ,bg_rect )# 主人公の能力を表示

    # メニュー項目のカーソル移動と決定入力を処理し、メニュー枠を描画する
    def menu_command (self ,bg ,fnt ,key ):
        ent =False 
        if self.menu_cmd >=len (MENU ):
            self.menu_cmd =len (MENU )-1 
        if self.input_up(key)and self.menu_cmd >0 :
            self.menu_cmd -=1 
        if self.input_down(key)and self.menu_cmd <len (MENU )-1 :
            self.menu_cmd +=1 
        if key [K_RETURN ]or key [K_z ]:
            ent =True 
        win_w =360 
        line_h =32 
        win_h =line_h *len (MENU )+20 
        screen_w ,screen_h =bg .get_size ()
        win_x =(screen_w -win_w )//2 
        win_y =(screen_h -win_h )//2 
        pygame .draw .rect (bg ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
        for i, label in enumerate (MENU ):
            y =win_y +10 +i *line_h 
            if self.menu_cmd ==i :
                self.draw_text (bg ,"▶",win_x +20 ,y ,fnt ,WHITE )
            self.draw_text (bg ,label ,win_x +50 ,y ,fnt ,WHITE )
        return ent 

    # 設定画面に表示する音量項目と自動装備項目の一覧を生成する
    def get_auto_equip_settings(self):
        options = [
            {"type": "level", "attr": "bgm_volume_level", "label": "BGM音量"},
            {"type": "level", "attr": "se_volume_level", "label": "効果音音量"},
        ]
        rules = [
            {"attr": "auto_equip_attack_sword", "action": "通常攻撃時", "group": "sword", "slot": 0},
            {"attr": "auto_equip_magic_staff", "action": "魔法使用時", "group": "sword", "slot": 1},
            {"attr": "auto_equip_bomb_cannon", "action": "爆弾使用時", "group": "sword", "slot": 2},
            {"attr": "auto_equip_guard_shield", "action": "守護使用時", "group": "shield", "slot": 2},
            {"attr": "auto_equip_potion_armor", "action": "傷薬使用時", "group": "armor", "slot": 2},
        ]
        for rule in rules:
            weapon_name = self.get_weapon_name(rule["group"], rule["slot"])
            owned = self.get_weapon_level(rule["group"], rule["slot"]) > 0
            options.append({
                "type": "bool",
                "attr": rule["attr"],
                "label": f'{rule["action"]}に自動的に{weapon_name}を装備する' if owned else "？？？",
                "group": rule["group"],
                "slot": rule["slot"],
                "enabled": owned,
            })
        return options

    # 設定画面を描画し、音量変更と自動装備ON/OFF入力を処理する
    def settings_command(self, bg, fnt, key):
        ent = False
        options = self.get_auto_equip_settings()
        if self.settings_cmd >= len(options):
            self.settings_cmd = len(options) - 1
        if self.input_up(key) and self.settings_cmd > 0:
            self.settings_cmd -= 1
        if self.input_down(key) and self.settings_cmd < len(options) - 1:
            self.settings_cmd += 1
        if key[K_RETURN] or key[K_z]:
            ent = True

        win_w = 860
        line_h = 32
        title_h = 46
        footer_h = 54
        win_h = title_h + line_h * len(options) + footer_h
        screen_w, screen_h = bg.get_size()
        win_x = (screen_w - win_w) // 2
        win_y = (screen_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)
        self.draw_text(bg, "設定を変える", win_x + 20, win_y + 10, fnt, WHITE)
        for i, option in enumerate(options):
            y = win_y + title_h + i * line_h
            if self.settings_cmd == i:
                self.draw_text(bg, "▶", win_x + 20, y, fnt, WHITE)
            if option.get("type") == "level":
                label_col = WHITE
                level = self.clamp_volume_level(getattr(self, option["attr"], 5))
                state = str(level)
                state_col = GRAY if level == 1 else WHITE
            else:
                if not option.get("enabled", True):
                    label_col = GRAY
                    state = "---"
                    state_col = GRAY
                else:
                    label_col = WHITE
                    state = "ON" if getattr(self, option["attr"], False) else "OFF"
                    state_col = GREEN if state == "ON" else GRAY
            self.draw_text(bg, option["label"], win_x + 52, y, fnt, label_col)
            self.draw_text(bg, state, win_x + win_w - 70, y, fnt, state_col)
        self.draw_text(bg, "[Z]/[Enter] 変更  [X]/[Back] 戻る", win_x + 20, win_y + win_h - 30, fnt, WHITE)
        return ent

    # 通常メニュー/戦闘中で共通の装備変更画面入力と戻り先遷移を処理する
    def handle_equip_screen_input(self, bg, fnt, key, back_idx, back_tmr=0, set_menu_back=False):
        if self.equip_back_lock:
            if not (key[K_x] or key[K_BACKSPACE]):
                self.equip_back_lock = False
        if self.equip_accept_lock:
            if not (key[K_RETURN] or key[K_z]):
                self.equip_accept_lock = False
        if (key[K_x] or key[K_BACKSPACE]) and not self.equip_back_lock:
            self.equip_back_lock = True
            if set_menu_back:
                self.menu_back_lock = True
            self.idx = back_idx
            self.tmr = back_tmr
            return
        ent = self.equip_grid_command(bg, fnt, key)
        if self.equip_accept_lock:
            ent = False
        if ent:
            if self.equip_weapon_index(self.equip_cursor):
                self.update_player_images()
            self.equip_accept_lock = True

    # 個数と増減可能な方向を表示する
    def draw_tool_quantity (self ,bg ,fnt ,x ,y ,count ,maximum ):
        self.draw_text (bg ,"<",x ,y ,fnt ,WHITE if count >1 else GRAY )
        count_text =str (count )
        self.draw_text (bg ,count_text ,x +42 -fnt .size (count_text )[0 ]//2 ,y ,fnt ,WHITE )
        self.draw_text (bg ,">",x +68 ,y ,fnt ,WHITE if count <maximum else GRAY )

    # どうぐ一覧、所持数、説明文、使用個数/強化選択ウィンドウを描画する
    def draw_tool_inventory (self ,bg ,fnt ):
        tools =self.get_tool_entries ()
        win_w =520
        line_h =36
        header_h =46
        win_h =header_h +line_h *len (tools )+40
        screen_w ,screen_h =bg .get_size ()
        win_x =(screen_w -win_w )//2
        win_y =(screen_h -win_h )//2
        pygame .draw .rect (bg ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
        pygame .draw .rect (bg ,WHITE ,[win_x ,win_y ,win_w ,win_h ],2 )
        self.draw_text (bg ,"どうぐ一覧",win_x +20 ,win_y +12 ,fnt ,WHITE )
        start_y =win_y +header_h
        for i, tool in enumerate (tools ):
            name =tool ["name"]
            count =tool ["count"]
            y =start_y +i *line_h
            if i ==self.tool_cmd and not (self.tool_confirm_active or self.tool_growth_choice_active or self.tool_weapon_choice_active or self.tool_warp_choice_active):
                self.draw_text (bg ,"▶",win_x +8 ,y ,fnt ,WHITE )
            self.draw_text (bg ,name ,win_x +28 ,y ,fnt ,WHITE )
            cnt =f"x {count}"
            cnt_w =fnt .size (cnt )[0 ]
            self.draw_text (bg ,cnt ,win_x +win_w -30 -cnt_w ,y ,fnt ,WHITE )
        if len (tools )==0 :
            self.draw_text (bg ,"（どうぐなし）",win_x +28 ,start_y ,fnt ,WHITE )
        self.draw_text (bg ,"[X]/[Back] 戻る",win_x +win_w -170 ,win_y +win_h -32 ,fnt ,WHITE )
        selected_tool =None
        if len (tools )>0 and 0 <=self.tool_cmd <len (tools ):
            selected_tool =tools [self.tool_cmd ]
        self.draw_tool_description (bg ,fnt ,selected_tool )
        if self.tool_confirm_active and len (tools )>0 :
            box_w =220
            box_h =106
            box_x =win_x +win_w -box_w -20
            box_y =win_y +win_h -box_h -46
            pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
            pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
            self.draw_text (bg ,"いくつ使用しますか？" ,box_x +16 ,box_y +10 ,fnt ,WHITE )
            if self.tool_confirm_cmd ==0 :
                self.draw_text (bg ,"▶",box_x +16 ,box_y +44 ,fnt ,WHITE )
            self.draw_tool_quantity (bg ,fnt ,box_x +48 ,box_y +44 ,self.tool_use_count ,self.get_recovery_tool_max (selected_tool ["id"]))
            if self.tool_confirm_cmd ==1 :
                self.draw_text (bg ,"▶",box_x +16 ,box_y +72 ,fnt ,WHITE )
            self.draw_text (bg ,"使用しない",box_x +42 ,box_y +72 ,fnt ,WHITE )
        if self.tool_growth_choice_active :
            options =["生命 +4","攻撃 +2","魔力 +100"]
            box_w =250
            box_h =148
            box_x =win_x +win_w -box_w -20
            box_y =win_y +win_h -box_h -46
            pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
            pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
            self.draw_text (bg ,"強化対象を選んでください",box_x +16 ,box_y +10 ,fnt ,WHITE )
            for i ,label in enumerate (options ):
                y =box_y +44 +i *28
                if self.tool_growth_choice_cmd ==i :
                    self.draw_text (bg ,"▶",box_x +16 ,y ,fnt ,WHITE )
                self.draw_text (bg ,label ,box_x +42 ,y ,fnt ,WHITE )
        if self.tool_weapon_choice_active :
            options =self.tool_weapon_choice_targets
            line_h_choice =26
            box_w =420
            box_h =84 +line_h_choice *max (1 ,len (options ))
            box_x =win_x +win_w -box_w -20
            box_y =win_y +win_h -box_h -46
            pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
            pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
            prompt =self.tool_weapon_choice_prompt if self.tool_weapon_choice_prompt else "どの武器に使用しますか？"
            self.draw_text (bg ,prompt ,box_x +16 ,box_y +10 ,fnt ,WHITE )
            for i ,target in enumerate (options ):
                label =f"{target ['name']} Lv.{target ['level']}"
                y =box_y +46 +i *line_h_choice
                if self.tool_weapon_choice_cmd ==i :
                    self.draw_text (bg ,"▶",box_x +16 ,y ,fnt ,WHITE )
                text_col =WHITE if target .get ("can_upgrade",True )else GRAY
                self.draw_text (bg ,label ,box_x +42 ,y ,fnt ,text_col )
                if self.tool_weapon_choice_cmd ==i and target .get ("can_upgrade",True ):
                    self.draw_tool_quantity (bg ,fnt ,box_x +box_w -105 ,y ,self.tool_use_count ,self.get_weapon_upgrade_max (target ))
        if self.tool_warp_choice_active :
            options =self.get_warp_choice_entries ()
            line_h_choice =26
            box_w =300
            box_h =84 +line_h_choice *max (1 ,len (options ))
            box_x =win_x +win_w -box_w -20
            box_y =win_y +win_h -box_h -46
            pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
            pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
            self.draw_text (bg ,"行き先",box_x +16 ,box_y +10 ,fnt ,WHITE )
            for i ,entry in enumerate (options ):
                y =box_y +46 +i *line_h_choice
                if self.tool_warp_choice_cmd ==i :
                    self.draw_text (bg ,"▶",box_x +16 ,y ,fnt ,WHITE )
                self.draw_text (bg ,entry ["label"],box_x +42 ,y ,fnt ,WHITE )

    # 選択中どうぐの説明文やアイテムレベルを画面下部に表示する
    def draw_tool_description (self ,bg ,fnt ,tool ):
        if tool is None :
            tool_id =""
            desc =""
        else :
            tool_id =tool ["id"]
            desc =TOOL_INFO .get (tool_id ,"情報が登録されていません。")
        if self.tool_notice_timer >0 and self.tool_notice_text:
            desc =self.tool_notice_text
            self.tool_notice_timer -=1
            if self.tool_notice_timer <=0:
                self.tool_notice_text =""
        elif self.tool_warp_choice_active:
            desc ="どこに　ワープしますか？"
        if tool_id !=self.tool_desc_tool_id :
            self.tool_desc_tool_id =tool_id
        self.draw_bottom_description_window (bg ,fnt ,desc )

    # 画面下部セリフウィンドウの座標・サイズ・本文位置を計算する
    def get_dialog_window_layout(self, bg):
        view_rect =getattr (self ,"dungeon_view_rect",None )
        if view_rect :
            view_left ,view_top ,view_w ,view_h =view_rect
        else :
            view_left =0
            view_top =0
            view_w ,view_h =bg .get_size ()
        scale_x =view_w /880
        scale_y =view_h /720
        dlg_x =view_left +int (40 *scale_x )
        dlg_y =view_top +int ((525 /720 )*view_h )
        dlg_w =max (1 ,int (800 *scale_x ))
        dlg_h =max (1 ,int (160 *scale_y ))
        text_x =view_left +int (60 *scale_x )
        text_y =view_top +int (560 *scale_y )
        line_h =max (1 ,int (28 *scale_y ))
        prompt_x =view_left +int (700 *scale_x )
        prompt_y =view_top +int (640 *scale_y )
        return {
            "view_left": view_left,
            "view_top": view_top,
            "view_w": view_w,
            "view_h": view_h,
            "scale_x": scale_x,
            "scale_y": scale_y,
            "dlg_x": dlg_x,
            "dlg_y": dlg_y,
            "dlg_w": dlg_w,
            "dlg_h": dlg_h,
            "text_x": text_x,
            "text_y": text_y,
            "line_h": line_h,
            "prompt_x": prompt_x,
            "prompt_y": prompt_y,
        }

    # 共通セリフウィンドウの黒背景と白枠を描画する
    def draw_dialog_window(self, bg, layout, alpha=255):
        dialog = pygame.Surface((layout["dlg_w"], layout["dlg_h"]), pygame.SRCALPHA)
        dialog.fill((0, 0, 0, alpha))
        bg.blit(dialog, [layout["dlg_x"], layout["dlg_y"]])
        pygame.draw.rect(bg, WHITE, [layout["dlg_x"], layout["dlg_y"], layout["dlg_w"], layout["dlg_h"]], 2)

    # 改行を含むセリフ本文を共通レイアウトに従って複数行描画する
    def draw_dialog_text(self, bg, fnt, layout, text):
        if len(text) <= 0:
            return
        parts = text.split("\n")
        for i, part in enumerate(parts):
            self.draw_text(bg, part, layout["text_x"], layout["text_y"] + i * layout["line_h"], fnt, WHITE)

    # 文字送りの経過時間に応じて現在表示すべきセリフ部分文字列を返す
    def step_talk_text(self, lines, talk_index, talk_char_count, talk_last_tick, interval_ms=100):
        visible = ""
        if talk_index < len(lines):
            line = lines[talk_index]
            now = pygame.time.get_ticks()
            if talk_char_count < len(line) and now - talk_last_tick >= interval_ms:
                talk_char_count += 1
                talk_last_tick = now
            visible = line[:talk_char_count]
        return visible, talk_index, talk_char_count, talk_last_tick

    # Z/Enter入力で現在行を全文表示または次の行へ進める
    def advance_talk_text(self, lines, talk_index, talk_char_count, talk_last_tick):
        if talk_index < len(lines):
            line = lines[talk_index]
            if talk_char_count < len(line):
                talk_char_count = len(line)
            else:
                talk_index += 1
                talk_char_count = 0
                talk_last_tick = pygame.time.get_ticks()
        finished = talk_index >= len(lines)
        return talk_index, talk_char_count, talk_last_tick, finished

    # itemWall系イベントのセリフ描画と入力進行を共通処理する
    def step_item_event_talk(self, bg, fnt, layout, accept, show_prompt=True):
        visible ,self.item_talk_index ,self.item_talk_char_count ,self.item_talk_last_tick =self.step_talk_text (
            self.item_talk_lines ,
            self.item_talk_index ,
            self.item_talk_char_count ,
            self.item_talk_last_tick
        )
        self.draw_dialog_text (bg ,fnt ,layout ,visible )
        if show_prompt:
            self.draw_text (bg ,"[Z]/[Enter]",layout ["prompt_x"],layout ["prompt_y"],fnt ,WHITE )
        finished =False
        if accept:
            self.item_talk_index ,self.item_talk_char_count ,self.item_talk_last_tick ,finished =self.advance_talk_text (
                self.item_talk_lines ,
                self.item_talk_index ,
                self.item_talk_char_count ,
                self.item_talk_last_tick
            )
        return finished

    # 画面下部の共通セリフ枠に説明文を即時表示する
    def draw_bottom_description_window (self ,bg ,fnt ,desc ):
        layout =self.get_dialog_window_layout (bg )
        self.draw_dialog_window (bg ,layout ,alpha =255 )
        self.draw_dialog_text (bg ,fnt ,layout ,desc )

    # 装備変更画面で選択中武具の説明を、所持中の場合だけ表示する
    def draw_equip_description (self ,bg ,fnt ):
        if not (0 <=self.equip_cursor <9 ):
            desc =""
        elif not self.is_weapon_owned (self.equip_cursor ):
            desc =""
        else :
            trap_id =self.display_index_to_weapon_id (self.equip_cursor )
            desc =WEAPON_INFO .get (trap_id ,"情報が登録されていません。")
        self.draw_bottom_description_window (bg ,fnt ,desc )

    # アイテム図鑑で選択中アイテムのレベルと説明を画面下部に表示する
    def draw_zukan_description(self, bg, fnt):
        desc = ""
        if self.zukan_kind == 1 and 0 <= self.zukan_cursor < 3:
            item_name = TRE_NAME[self.zukan_cursor]
            item_level = [self.potion_lv, self.blazegem_lv, self.guard_lv][self.zukan_cursor] + 1
            base_desc = ITEM_INFO.get(self.zukan_cursor, "情報が登録されていません。")
            desc = f"{item_name}　レベル{item_level}\n{base_desc}"
        self.draw_bottom_description_window(bg, fnt, desc)

    # どうぐ一覧に表示するアイテム名・個数・内部IDを現在所持状態から作る
    def get_tool_entries (self ):
        tools =[]
        if self.truth_fragment >0 :
            tools .append ({"id":"truth_fragment","name":TRE_NAME [10 ],"count":self.truth_fragment ,"usable":False })
        if self.tool_food >0 :
            tools .append ({"id":"food","name":TRE_NAME [3 ],"count":self.tool_food ,"usable":True })
        if self.tool_magic_water >0 :
            tools .append ({"id":"magic_water","name":TRE_NAME [4 ],"count":self.tool_magic_water ,"usable":True })
        if self.tool_magic_seed >0 :
            tools .append ({"id":"magic_seed","name":TRE_NAME [5 ],"count":self.tool_magic_seed ,"usable":True })
        if self.tool_growth >0 :
            tools .append ({"id":"growth_essence","name":TRE_NAME [6 ],"count":self.tool_growth ,"usable":True })
        if self.tool_shield_harden >0 :
            tools .append ({
                "id":"shield_harden",
                "name":TRE_NAME [8 ],
                "count":self.tool_shield_harden ,
                "usable":any (target .get ("can_upgrade",True )for target in self.get_weapon_upgrade_targets ("shield_harden"))
            })
        if self.tool_armor_patch >0 :
            tools .append ({
                "id":"armor_patch",
                "name":TRE_NAME [9 ],
                "count":self.tool_armor_patch ,
                "usable":any (target .get ("can_upgrade",True )for target in self.get_weapon_upgrade_targets ("armor_patch"))
            })
        if self.tool_sword_polish >0 :
            tools .append ({
                "id":"sword_polish",
                "name":TRE_NAME [7 ],
                "count":self.tool_sword_polish ,
                "usable":any (target .get ("can_upgrade",True )for target in self.get_weapon_upgrade_targets ("sword_polish"))
            })
        if self.tool_warp >0 :
            tools .append ({"id":"warp","name":TRE_NAME [11 ],"count":self.tool_warp ,"usable":True })
        if self.empty_can >0 :
            tools .append ({"id":"empty_can","name":"空き缶","count":self.empty_can ,"usable":False })
        if self.heirloom_pendant >0 :
            tools .append ({"id":"heirloom_pendant","name":"形見のペンダント","count":self.heirloom_pendant ,"usable":False })
        tool_order ={tool_id:i for i ,tool_id in enumerate (TOOL_INFO )}
        return sorted (tools ,key =lambda tool: tool_order [tool ["id" ]])

    # 強化素材使用時に選べる所持武具を装備中優先かつ上限到達を下に並べて返す
    def get_weapon_upgrade_targets (self ,tool_id ):
        targets =[]
        if tool_id =="sword_polish":
            weapon_list =self.pl_sword
            mapping =[(0 ,2 ),(1 ,5 ),(2 ,8 )]
            group ="sword"
        elif tool_id =="shield_harden":
            weapon_list =self.pl_shield
            mapping =[(0 ,0 ),(1 ,3 ),(2 ,6 )]
            group ="shield"
        elif tool_id =="armor_patch":
            weapon_list =self.pl_armor
            mapping =[(0 ,1 ),(1 ,4 ),(2 ,7 )]
            group ="armor"
        else :
            return targets
        equipped_slot =getattr (self ,EQUIP_SLOT_ATTRS [group ])
        for slot ,trap_id in mapping:
            if weapon_list [slot ]>0 :
                targets .append ({
                    "group":group ,
                    "slot":slot ,
                    "trap_id":trap_id ,
                    "name":WPN_NAME [trap_id ],
                    "level":weapon_list [slot ],
                    "can_upgrade":weapon_list [slot ]<99 ,
                })
        targets .sort (
            key =lambda target :(
                0 if target ["can_upgrade"] else 1 ,
                0 if (target ["can_upgrade"] and target ["slot"]==equipped_slot )else 1 ,
                target ["slot"]
            )
        )
        return targets

    # 武具強化候補の中から最初に選択可能な項目indexを返す
    def find_first_upgradable_target_index (self ,targets ):
        for i ,target in enumerate (targets ):
            if target .get ("can_upgrade",True ):
                return i
        return -1

    # 武具強化選択カーソルを、上限到達項目を飛ばして上下移動する
    def move_weapon_choice_cursor (self ,step ):
        if not self.tool_weapon_choice_targets :
            return
        idx =self.tool_weapon_choice_cmd +step
        while 0 <=idx <len (self.tool_weapon_choice_targets ):
            if self.tool_weapon_choice_targets [idx ].get ("can_upgrade",True ):
                self.tool_weapon_choice_cmd =idx
                return
            idx +=step

    # 強化素材に対応する武具選択ウィンドウを開ける状態へ初期化する
    def start_weapon_upgrade_choice (self ,tool_id ):
        targets =self.get_weapon_upgrade_targets (tool_id )
        if len (targets )==0 :
            return False
        first_upgradable =self.find_first_upgradable_target_index (targets )
        if first_upgradable <0 :
            return False
        self.tool_weapon_choice_active =True
        self.tool_weapon_choice_cmd =first_upgradable
        self.tool_weapon_choice_targets =targets
        self.tool_weapon_choice_tool_id =tool_id
        self.tool_weapon_choice_prompt ="どの武器に使用しますか？"
        self.tool_use_count =1
        return True

    # 素材の所持数と武具レベルの上限から、使用できる最大個数を返す
    def get_weapon_upgrade_max (self ,target ):
        group =target ["group"]
        level =getattr (self ,WEAPON_LEVEL_ATTRS [group ])[target ["slot"]]
        return min (getattr (self ,WEAPON_UPGRADE_ITEM_ATTRS [group ]),max (0 ,99 -level ))

    # 選択された所持武具を指定個数分強化し、対応する素材を消費する
    def apply_weapon_upgrade (self ):
        if not self.tool_weapon_choice_active:
            return False
        if not (0 <=self.tool_weapon_choice_cmd <len (self.tool_weapon_choice_targets )):
            return False
        target =self.tool_weapon_choice_targets [self.tool_weapon_choice_cmd ]
        if not target .get ("can_upgrade",True ):
            return False
        group =target ["group"]
        slot =target ["slot"]
        levels =getattr (self ,WEAPON_LEVEL_ATTRS [group ])
        amount =min (self.tool_use_count ,self.get_weapon_upgrade_max (target ))
        if levels [slot ]<=0 or amount <=0 :
            return False
        item_attr =WEAPON_UPGRADE_ITEM_ATTRS [group ]
        setattr (self ,item_attr ,getattr (self ,item_attr )-amount )
        levels [slot ]+=amount
        return True

    # 回復効果が残る個数と所持数から、使用できる最大個数を返す
    def get_recovery_tool_max (self ,tool_id ):
        recovery ={
            "food": (self.tool_food ,40 ,0 ),
            "magic_water": (self.tool_magic_water ,20 ,20 ),
            "magic_seed": (self.tool_magic_seed ,0 ,100 ),
        }
        count ,life_amount ,mag_amount =recovery [tool_id]
        life_missing =max (0 ,self.pl_lifemax -self.pl_life )
        mag_missing =max (0 ,self.pl_magmax -self.pl_mag )
        life_count =(life_missing +life_amount -1 )//life_amount if life_amount else 0
        mag_count =(mag_missing +mag_amount -1 )//mag_amount if mag_amount else 0
        return min (count ,max (life_count ,mag_count ))

    # 薬草・精霊水・魔結晶を指定個数使用し、生命/魔力やチュートリアル進行を更新する
    def use_selected_tool (self ,tool_id ,amount =1 ):
        amount =min (amount ,self.get_recovery_tool_max (tool_id ))
        if amount <=0 :
            return
        if tool_id =="food" and self.tool_food >0 :
            self.tool_food -=amount
            self.pl_life =min (self.pl_life +40 *amount ,self.pl_lifemax )
        elif tool_id =="magic_water" and self.tool_magic_water >0 :
            self.tool_magic_water -=amount
            self.pl_life =min (self.pl_life +20 *amount ,self.pl_lifemax )
            self.pl_mag =min (self.pl_mag +20 *amount ,self.pl_magmax )
        elif tool_id =="magic_seed" and self.tool_magic_seed >0 :
            self.tool_magic_seed -=amount
            self.pl_mag =min (self.pl_mag +100 *amount ,self.pl_magmax )
            if self.tutorial_enabled and self.floor ==1 :
                self.tutorial_progress ["room4_item_used"]=True
                self.update_tutorial_floor_state ()

    # どうぐ使用不可などの短時間通知メッセージを設定する
    def show_tool_notice (self ,text ,duration =90 ):
        self.tool_notice_text =text
        self.tool_notice_timer =duration

    # 記憶済みワープ先の表示名と遷移先階を、キャンセル項目込みで返す
    def get_warp_choice_entries (self ):
        entries =[]
        for floor in sorted (self.floor_warp_floors ):
            if floor >100:
                entries .append ({"label":f"Extra {floor -100}","floor":100,"extra_stage":floor -100})
            else:
                entries .append ({"label":f"地下 {floor}階","floor":floor,"extra_stage":0})
        entries .append ({"label":"ワープしない","floor":None})
        return entries

    # 選択中ワープ先へ移動する画面切り替えを開始し、ワープを1個消費する
    def apply_warp_choice (self ):
        entries =self.get_warp_choice_entries ()
        if not (0 <=self.tool_warp_choice_cmd <len (entries )):
            return False
        target_floor =entries [self.tool_warp_choice_cmd ]["floor"]
        self.tool_warp_choice_active =False
        if target_floor is None:
            return False
        self.extra_stage =entries [self.tool_warp_choice_cmd ].get ("extra_stage",0 )
        self.tool_warp =max (0 ,self.tool_warp -1 )
        self.save_from_stair =False
        self.save_from_boss_talk =False
        self.boss_transition_mode =False
        self.floor_transition_delta =0
        self.floor_transition_target =target_floor
        self.idx =110
        self.tmr =0
        return True

    # 成長エキスを消費し、生命・攻撃・魔力の選択強化を適用する
    def use_growth_essence (self ,target ):
        if self.tool_growth <=0 :
            return
        self.tool_growth -=1
        if target =="life":
            self.pl_lifemax +=4
        elif target =="str":
            self.pl_str +=2
        elif target =="mag":
            self.pl_magmax +=100
            self.pl_mag +=100
        self.clamp_player_core_stats ()

    # 現在の図鑑カテゴリに応じてグリッド数・件数・タイトルを返す
    def get_zukan_layout(self):
        if self.zukan_kind == 0:
            return 4, 7, len(EMY_ZUKAN_IDS), "敵の図鑑"
        return 3, 1, 3, "アイテムの図鑑"

    # 装備画面の表示indexに対応する武具を所持しているか判定する
    def is_weapon_owned(self, weapon_index):
        group, slot = self.weapon_index_to_group_slot(weapon_index)
        return self.get_weapon_level(group, slot) > 0

    # 図鑑表示対象の敵が遭遇済みで名前や詳細を見せられるか判定する
    def is_enemy_encountered_for_zukan(self, enemy_index):
        if not (0 <= enemy_index < len(EMY_ZUKAN_IDS)):
            return False
        enemy_id = EMY_ZUKAN_IDS[enemy_index]
        return enemy_id in self.encountered_enemies

    # 敵図鑑で使う敵画像をIDから読み込みキャッシュする
    def get_enemy_catalog_image(self, enemy_id):
        if enemy_id in self.zukan_enemy_cache:
            return self.zukan_enemy_cache[enemy_id]
        paths = []
        if enemy_id >= 110:
            paths.append(self.path + f"/image/boss/boss_{enemy_id - 110}.png")
        else:
            paths.extend(self.path + f"/image/enemy/enemy{enemy_id}_{i}.png" for i in range(4))
        img = None
        for path in paths:
            if os.path.exists(path):
                img = pygame.image.load(path)
                break
        if img is None:
            img = pygame.Surface((240, 240), pygame.SRCALPHA)
            img.fill((40, 40, 40, 255))
            pygame.draw.rect(img, WHITE, [0, 0, 240, 240], 2)
        self.zukan_enemy_cache[enemy_id] = img
        return img

    # 敵図鑑一覧で使う0.5倍サムネイル画像を作成してキャッシュする
    def get_enemy_catalog_thumb_image(self, enemy_id):
        cache_key = ("thumb", enemy_id)
        if cache_key in self.zukan_enemy_cache:
            return self.zukan_enemy_cache[cache_key]
        img = self.get_enemy_catalog_image(enemy_id)
        thumb_w = max(1, int(img.get_width() * ZUKAN_ENEMY_THUMB_SCALE))
        thumb_h = max(1, int(img.get_height() * ZUKAN_ENEMY_THUMB_SCALE))
        thumb = pygame.transform.scale(img, (thumb_w, thumb_h))
        self.zukan_enemy_cache[cache_key] = thumb
        return thumb

    # 敵図鑑詳細で左右移動したとき、次に表示できる遭遇済み敵のindexを返す
    def find_zukan_detail_neighbor(self, step):
        idx = self.zukan_detail + step
        while 0 <= idx < len(EMY_ZUKAN_IDS):
            if self.is_enemy_encountered_for_zukan(idx):
                return idx
            idx += step
        return -1

    # 記録メニュー内のカテゴリ選択を処理し、敵/アイテム/資料/プロローグを選ばせる
    def zukan_category_command(self, bg, fnt, key):
        ent = False
        options = ["敵の図鑑", "アイテムの図鑑", "資料を見る", "プロローグを見る"]
        if self.zukan_menu_cmd >= len(options):
            self.zukan_menu_cmd = len(options) - 1
        if self.input_up(key) and self.zukan_menu_cmd > 0:
            self.zukan_menu_cmd -= 1
        if self.input_down(key) and self.zukan_menu_cmd < len(options) - 1:
            self.zukan_menu_cmd += 1
        if key[K_RETURN] or key[K_z]:
            ent = True
        win_w = 360
        line_h = 32
        win_h = line_h * len(options) + 20
        screen_w, screen_h = bg.get_size()
        win_x = (screen_w - win_w) // 2
        win_y = (screen_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)
        for i, label in enumerate(options):
            y = win_y + 10 + i * line_h
            if self.zukan_menu_cmd == i:
                self.draw_text(bg, "▶", win_x + 20, y, fnt, WHITE)
            self.draw_text(bg, label, win_x + 50, y, fnt, WHITE)
        return ent

    # 読了済みWALL_BOOKのフロア番号と資料タイトルを表示順に返す
    def get_book_record_entries(self):
        return [(floor, title) for floor, title in WALL_BOOK_TITLES.items() if floor in self.wall_book_read_floors and floor in WALL_BOOK]

    # 資料一覧のカーソル移動と決定入力を処理し、コマンド型の資料枠を描画する
    def book_record_command(self, bg, fnt, key, entries):
        ent = False
        if len(entries) == 0:
            self.book_cmd = 0
        elif self.book_cmd >= len(entries):
            self.book_cmd = len(entries) - 1
        if self.input_up(key) and self.book_cmd > 0:
            self.book_cmd -= 1
        if self.input_down(key) and len(entries) > 0 and self.book_cmd < len(entries) - 1:
            self.book_cmd += 1
        if key[K_RETURN] or key[K_z]:
            ent = True
        win_w = 420
        line_h = 32
        row_count = max(1, len(entries))
        win_h = 82 + line_h * row_count
        screen_w, screen_h = bg.get_size()
        win_x = (screen_w - win_w) // 2
        win_y = (screen_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)
        self.draw_text(bg, "資料を見る", win_x + 20, win_y + 12, fnt, WHITE)
        start_y = win_y + 48
        if len(entries) == 0:
            self.draw_text(bg, "（資料なし）", win_x + 50, start_y, fnt, WHITE)
        else:
            for i, (_, title) in enumerate(entries):
                y = start_y + i * line_h
                if self.book_cmd == i:
                    self.draw_text(bg, "▶", win_x + 20, y, fnt, WHITE)
                self.draw_text(bg, title, win_x + 50, y, fnt, WHITE)
        self.draw_text(bg, "[X]/[Back] 戻る", win_x + win_w - 170, win_y + win_h - 30, fnt, WHITE)
        return ent

    # 図鑑グリッドのカーソル移動と敵詳細表示への決定入力を処理する
    def zukan_grid_command(self, bg, fnt, key):
        ent = False
        cols, rows, count, title = self.get_zukan_layout()
        if count <= 0:
            return ent
        if self.zukan_cursor >= count:
            self.zukan_cursor = count - 1
        row = self.zukan_cursor // cols
        col = self.zukan_cursor % cols
        if self.input_up(key) and row > 0:
            nxt = self.zukan_cursor - cols
            if nxt < count:
                self.zukan_cursor = nxt
        if self.input_down(key) and row < rows - 1:
            nxt = self.zukan_cursor + cols
            if nxt < count:
                self.zukan_cursor = nxt
        if self.input_left(key) and col > 0:
            nxt = self.zukan_cursor - 1
            if nxt < count:
                self.zukan_cursor = nxt
        if self.input_right(key) and col < cols - 1:
            nxt = self.zukan_cursor + 1
            if nxt < count:
                self.zukan_cursor = nxt
        if key[K_RETURN] or key[K_z]:
            ent = True
        cell = 72
        gap = 10
        pad = 20
        title_h = 30
        win_w = pad * 2 + cols * cell + (cols - 1) * gap
        win_h = pad * 2 + rows * cell + (rows - 1) * gap + title_h
        screen_w, screen_h = bg.get_size()
        win_x = (screen_w - win_w) // 2
        win_y = (screen_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)
        self.draw_text(bg, title, win_x + 20, win_y + 8, fnt, WHITE)

        start_x = win_x + pad
        start_y = win_y + pad + title_h
        total = cols * rows
        item_names = ["傷薬", "爆弾", "守護"]
        for i in range(total):
            r = i // cols
            c = i % cols
            x = start_x + c * (cell + gap)
            y = start_y + r * (cell + gap)
            if i < count:
                if self.zukan_kind == 0:
                    if self.is_enemy_encountered_for_zukan(i):
                        enemy_id = EMY_ZUKAN_IDS[i]
                        crop_x, crop_y = EMY_ZUKAN_CROP[enemy_id]
                        img = self.get_enemy_catalog_thumb_image(enemy_id)
                        crop_x = min(max(0, int(crop_x * ZUKAN_ENEMY_THUMB_SCALE)), max(0, img.get_width() - cell))
                        crop_y = min(max(0, int(crop_y * ZUKAN_ENEMY_THUMB_SCALE)), max(0, img.get_height() - cell))
                        bg.blit(img, [x, y], pygame.Rect(crop_x, crop_y, cell, cell))
                    else:
                        self.draw_text(bg, "？", x + cell // 2 - 8, y + cell // 2 - 10, fnt, WHITE)
                else:
                    label = item_names[i]
                    self.draw_text(bg, label, x + 8, y + cell // 2 - 10, fnt, WHITE)
                pygame.draw.rect(bg, WHITE, [x, y, cell, cell], 1)
            else:
                pygame.draw.rect(bg, (80, 80, 80), [x, y, cell, cell], 1)
            if i == self.zukan_cursor:
                pygame.draw.rect(bg, (255, 220, 90), [x, y, cell, cell], 3)

        if self.zukan_kind == 1:
            self.draw_zukan_description(bg, fnt)
        return ent

    # 敵図鑑の詳細画面に敵画像・名前・説明文を表示する
    def draw_zukan_detail(self, bg, fnt):
        if not (0 <= self.zukan_detail < len(EMY_ZUKAN_IDS)):
            return
        enemy_id = EMY_ZUKAN_IDS[self.zukan_detail]
        name = EMY_NAME.get(enemy_id, f"Enemy {enemy_id}")
        info = ENEMY_INFO.get(enemy_id, "情報が登録されていません。")
        img = self.get_enemy_catalog_image(enemy_id)

        view_rect = getattr(self, "dungeon_view_rect", None)
        if view_rect:
            view_left, view_top, view_w, view_h = view_rect
        else:
            view_left, view_top, view_w, view_h = self.blit_scaled_bg(bg, self.imgBtlBG, 0, 0, False)
        win_w = int(view_w * 0.9)
        win_h = 430
        win_x = view_left + (view_w - win_w) // 2
        win_y = view_top + (view_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)

        max_w = 260
        max_h = 260
        scale = min(max_w / max(1, img.get_width()), max_h / max(1, img.get_height()))
        draw_img = pygame.transform.scale(img, (max(1, int(img.get_width() * scale)), max(1, int(img.get_height() * scale))))
        img_x = win_x + 30 + (max_w - draw_img.get_width()) // 2
        img_y = win_y + 90 + (max_h - draw_img.get_height()) // 2
        bg.blit(draw_img, [img_x, img_y])
        pygame.draw.rect(bg, WHITE, [win_x + 30, win_y + 90, max_w, max_h], 1)

        text_x = win_x + 320
        text_w = max(1, win_x + win_w - 30 - text_x)
        self.draw_text(bg, name, text_x, win_y + 45, self.get_font(22), WHITE)
        parts = []
        for raw_line in str(info).split("\n"):
            line = ""
            for ch in raw_line:
                if line and fnt.size(line + ch)[0] > text_w:
                    parts.append(line)
                    line = ch
                else:
                    line += ch
            parts.append(line)
        for i, part in enumerate(parts):
            self.draw_text(bg, part, text_x, win_y + 110 + i * 28, fnt, WHITE)
        self.draw_text(bg, "[X]/[Back] 戻る", win_x + win_w - 180, win_y + win_h - 36, fnt, WHITE)
        arrow_font = self.get_font(44)
        if self.find_zukan_detail_neighbor(-1) >= 0:
            self.draw_text(bg, "←", win_x - 54, win_y + win_h // 2 - 24, arrow_font, WHITE)
        if self.find_zukan_detail_neighbor(1) >= 0:
            self.draw_text(bg, "→", win_x + win_w + 18, win_y + win_h // 2 - 24, arrow_font, WHITE)

    # 3x3装備変更グリッドの移動・決定入力と武具名表示を処理する
    def equip_grid_command(self, bg, fnt, key):
        ent = False
        cols, rows, count = 3, 3, 9
        if self.equip_cursor >= count:
            self.equip_cursor = count - 1
        row = self.equip_cursor // cols
        col = self.equip_cursor % cols
        if self.input_up(key) and row > 0:
            self.equip_cursor -= cols
        if self.input_down(key) and row < rows - 1:
            self.equip_cursor += cols
        if self.input_left(key) and col > 0:
            self.equip_cursor -= 1
        if self.input_right(key) and col < cols - 1:
            self.equip_cursor += 1
        if key[K_RETURN] or key[K_z]:
            ent = True

        cell_w = int(72 * 1.7)
        cell_h = 72
        gap_x = 10
        gap_y = 10
        label_w = 36
        pad = 20
        title_h = 30
        footer_h = 38
        win_w = pad * 2 + label_w + cols * cell_w + (cols - 1) * gap_x
        win_h = pad * 2 + rows * cell_h + (rows - 1) * gap_y + title_h + footer_h
        screen_w, screen_h = bg.get_size()
        win_x = (screen_w - win_w) // 2
        win_y = (screen_h - win_h) // 2
        pygame.draw.rect(bg, BLACK, [win_x, win_y, win_w, win_h])
        pygame.draw.rect(bg, WHITE, [win_x, win_y, win_w, win_h], 2)
        self.draw_text(bg, "装備を変える", win_x + 20, win_y + 8, fnt, WHITE)

        start_x = win_x + pad + label_w
        start_y = win_y + pad + title_h
        row_labels = ["盾", "鎧", "剣"]
        for row in range(rows):
            ly = start_y + row * (cell_h + gap_y) + cell_h // 2 - 10
            self.draw_text(bg, row_labels[row], win_x + pad + 4, ly, fnt, WHITE)
        for i in range(count):
            r = i // cols
            c = i % cols
            x = start_x + c * (cell_w + gap_x)
            y = start_y + r * (cell_h + gap_y)
            pygame.draw.rect(bg, WHITE, [x, y, cell_w, cell_h], 1)
            owned = self.is_weapon_owned(i)
            trap_id = self.display_index_to_weapon_id(i)
            if owned:
                group, slot = self.weapon_index_to_group_slot(i)
                level = self.get_weapon_level(group, slot)
                self.draw_text(bg, WPN_NAME[trap_id], x + 8, y + 14, fnt, WHITE)
                self.draw_text(bg, f"Lv.{level}", x + 8, y + 40, fnt, WHITE)
            else:
                self.draw_text(bg, "？", x + 8, y + cell_h // 2 - 10, fnt, WHITE)
            if self.is_weapon_equipped_index(i):
                pygame.draw.rect(bg, GREEN, [x + 2, y + 2, cell_w - 4, cell_h - 4], 2)
            if i == self.equip_cursor:
                pygame.draw.rect(bg, (255, 220, 90), [x, y, cell_w, cell_h], 3)

        self.draw_text(bg, "[Z]/[Enter] 装備  [X]/[Back] 戻る", win_x + 20, win_y + win_h - 28, fnt, WHITE)
        self.draw_equip_description (bg ,fnt )
        return ent

    # セーブ枠の階数と難易度をタイトル・セーブ画面用の表示文字列にする
    def save_slot_labels (self ):
        labels =[]
        for i in range (3 ):
            progress = "Extra {}".format (self.extralist [i ]) if self.extralist [i ]>0 else "地下 {}階".format (self.floorlist [i ])
            labels .append ("data{}/{} : {}".format (i +1 ,MODE_LABELS [self.modelist [i ]],progress ))
        return labels

    # セーブスロット選択、上書き確認、セーブ画面描画を処理する
    def save_command (self ,bg ,fnt ,key ):
        ent =False 
        if self.load_accept_lock:
            if not (key [K_RETURN ]or key [K_z ]):
                self.load_accept_lock = False
        SAVE =self.save_slot_labels ()
        if key [K_1 ]:
            self.save_cmd =0 
            ent =True 
        if key [K_2 ]:
            self.save_cmd =1 
            ent =True 
        if key [K_3 ]:
            self.save_cmd =2 
            ent =True 
        if self.input_up(key)and self.save_cmd >0 :
            self.save_cmd -=1 
        if self.input_down(key)and self.save_cmd <2 :
            self.save_cmd +=1 
        if key [K_RETURN ]or key [K_z ]:
            if not self.load_accept_lock:
                ent =True
        win_w =460
        line_h =32 
        win_h =line_h *len (SAVE )+20 
        screen_w ,screen_h =bg .get_size ()
        win_x =(screen_w -win_w )//2 
        win_y =(screen_h -win_h )//2 
        pygame .draw .rect (bg ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
        for i, label in enumerate (SAVE ):
            y =win_y +10 +i *line_h 
            if self.save_cmd ==i :
                self.draw_text (bg ,"▶",win_x +20 ,y ,fnt ,WHITE )
            self.draw_text (bg ,label ,win_x +50 ,y ,fnt ,WHITE )
        return ent 

    # 階段に乗った時のセーブ有無選択を描画・処理する
    def stair_choice_command (self ,bg ,fnt ,key ,enable_input =True ):
        ent =False 
        options =[
            "下の階に移動",
            "下の階に移動＋データセーブ",
            "移動しない",
        ]
        if enable_input:
            if self.input_up(key)and self.stair_choice_cmd >0 :
                self.stair_choice_cmd -=1 
            if self.input_down(key)and self.stair_choice_cmd <len (options )-1 :
                self.stair_choice_cmd +=1 
            if key [K_RETURN ]or key [K_z ]:
                ent =True 
        win_w =560 
        line_h =32 
        win_h =line_h *len (options )+20 
        screen_w ,screen_h =bg .get_size ()
        win_x =(screen_w -win_w )//2 
        win_y =(screen_h -win_h )//2 
        pygame .draw .rect (bg ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
        pygame .draw .rect (bg ,WHITE ,[win_x ,win_y ,win_w ,win_h ],2 )
        for i, label in enumerate (options ):
            y =win_y +10 +i *line_h 
            if self.stair_choice_cmd ==i :
                self.draw_text (bg ,"▶",win_x +20 ,y ,fnt ,WHITE )
            self.draw_text (bg ,label ,win_x +50 ,y ,fnt ,WHITE )
        return ent 

    # エンディング後にExtra開始データを保存するか選択する
    def ending_extra_save_choice_command (self ,bg ,fnt ,key ,enable_input =True ):
        ent =False
        options =["はい","いいえ"]
        if enable_input:
            if self.input_up(key)and self.confirm_cmd >0 :
                self.confirm_cmd -=1
            if self.input_down(key)and self.confirm_cmd <len (options )-1 :
                self.confirm_cmd +=1
            if key [K_RETURN ]or key [K_z ]:
                ent =True
        layout =self.get_dialog_window_layout (bg )
        self.draw_dialog_window (bg ,layout ,alpha =255 )
        self.draw_dialog_text (bg ,fnt ,layout ,"セーブしますか？")
        scale_x =layout ["scale_x"]
        scale_y =layout ["scale_y"]
        view_left =layout ["view_left"]
        view_top =layout ["view_top"]
        sel_line_h =max (1 ,int (25 *scale_y ))
        box_h =max (1 ,int (15 *scale_y ))+sel_line_h *len (options )
        box_w =max (1 ,int (280 *scale_x ))
        box_x =view_left +int (520 *scale_x )
        box_y =view_top +int (420 *scale_y )
        arrow_x =view_left +int (540 *scale_x )
        text_sel_x =view_left +int (560 *scale_x )
        arrow_y =view_top +int (435 *scale_y )
        pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
        pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
        for i ,option in enumerate (options ):
            if i ==self.confirm_cmd:
                self.draw_text (bg ,"▶",arrow_x ,arrow_y +i *sel_line_h ,fnt ,WHITE )
            self.draw_text (bg ,option ,text_sel_x ,arrow_y +i *sel_line_h ,fnt ,WHITE )
        return ent

    # ボスへ話しかける前の確認とセーブ選択を描画・処理する
    def boss_talk_choice_command (self ,bg ,fnt ,key ,enable_input =True ):
        ent =False
        options =["はい","セーブして話しかける","いいえ"]
        if enable_input:
            if self.input_up(key)and self.boss_talk_choice_cmd >0 :
                self.boss_talk_choice_cmd -=1
            if self.input_down(key)and self.boss_talk_choice_cmd <len (options )-1 :
                self.boss_talk_choice_cmd +=1
            if key [K_RETURN ]or key [K_z ]:
                ent =True
        view_rect =getattr (self ,"dungeon_view_rect",None )
        if view_rect :
            view_left ,view_top ,view_w ,view_h =view_rect
        else :
            view_left =0
            view_top =0
            view_w ,view_h =bg .get_size ()
        scale_x =view_w /880
        scale_y =view_h /720
        dlg_x =view_left +int (40 *scale_x )
        dlg_y =view_top +int (525 *scale_y )
        dlg_w =max (1 ,int (800 *scale_x ))
        dlg_h =max (1 ,int (160 *scale_y ))
        text_x =view_left +int (60 *scale_x )
        text_y =view_top +int (560 *scale_y )
        dialog =pygame .Surface ((dlg_w ,dlg_h ),pygame .SRCALPHA )
        dialog .fill ((0 ,0 ,0 ,255 ))
        bg .blit (dialog ,[dlg_x ,dlg_y ])
        pygame .draw .rect (bg ,WHITE ,[dlg_x ,dlg_y ,dlg_w ,dlg_h ],2 )
        for i ,line in enumerate (["強敵の気配を感じる","この階の探索を終了し、何者か確認しますか？"]):
            self.draw_text (bg ,line ,text_x ,text_y +i *int (30 *scale_y ),fnt ,WHITE )
        sel_line_h =max (1 ,int (25 *scale_y ))
        box_h =max (1 ,int (15 *scale_y ))+sel_line_h *len (options )
        box_w =max (1 ,int (360 *scale_x ))
        box_x =view_left +int (450 *scale_x )
        box_y =view_top +int (420 *scale_y )
        arrow_x =view_left +int (470 *scale_x )
        text_sel_x =view_left +int (490 *scale_x )
        arrow_y =view_top +int (435 *scale_y )
        pygame .draw .rect (bg ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
        pygame .draw .rect (bg ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
        for i, option in enumerate(options):
            if i == self.boss_talk_choice_cmd:
                self.draw_text (bg ,"▶",arrow_x ,arrow_y + i *sel_line_h ,fnt ,WHITE )
            self.draw_text (bg ,option ,text_sel_x ,arrow_y + i *sel_line_h ,fnt ,WHITE )
        return ent

    # 戦闘コマンドのショートカット、カーソル移動、使用不可表示、決定入力を処理する
    def battle_command (self ,bg ,fnt ,key ):
        ent =False 
        labels = ["攻撃", "魔法", "傷薬", "爆弾", "守護", "逃走", "情報", "装備", "設定"]
        disabled_labels = {
            1: self.pl_mag < 100,
            2: self.potion <= 0,
            3: self.blazegem <= 0,
            4: self.guard <= 0,
            5: self.tutorial_enabled,
        }
        unselectable_labels = {5: self.tutorial_enabled}
        # 戦闘コマンドが現在カーソル選択可能かを判定する
        def selectable (idx ):
            return idx is not None and not unselectable_labels .get (idx ,False )
        if not selectable (self.btl_cmd ):
            self.btl_cmd =0
        grid = [
            [0, 1, 5, 6, 8],
            [2, 3, 4, 7, None],
        ]
        if key [K_m ]:
            self.btl_cmd =1 
        if key [K_p ]:
            self.btl_cmd =2 
        if key [K_b ]:
            self.btl_cmd =3 
        if key [K_g ]:
            self.btl_cmd =4 
        row =0 
        col =0 
        for r, row_items in enumerate (grid ):
            for c, idx in enumerate (row_items ):
                if idx is not None and self.btl_cmd == idx:
                    row =r 
                    col =c 
                    break
        if self.input_up(key):
            if row >0 :
                new_row =row -1 
                max_col =max (i for i, v in enumerate (grid [new_row ]) if selectable (v ))
                new_col =min (col ,max_col )
                while new_col >=0 and not selectable (grid [new_row ][new_col ]):
                    new_col -=1 
                if new_col >=0 :
                    self.btl_cmd =grid [new_row ][new_col ]
        if self.input_down(key):
            if row <len (grid )-1 :
                new_row =row +1 
                max_col =max (i for i, v in enumerate (grid [new_row ]) if selectable (v ))
                new_col =min (col ,max_col )
                while new_col >=0 and not selectable (grid [new_row ][new_col ]):
                    new_col -=1 
                if new_col >=0 :
                    self.btl_cmd =grid [new_row ][new_col ]
        if self.input_left(key):
            if col >0 :
                new_col =col -1 
                while new_col >=0 and not selectable (grid [row ][new_col ]):
                    new_col -=1 
                if new_col >=0 :
                    self.btl_cmd =grid [row ][new_col ]
        if self.input_right(key):
            if col <len (grid [row ])-1 :
                new_col =col +1 
                while new_col <len (grid [row ]) and not selectable (grid [row ][new_col ]):
                    new_col +=1 
                if new_col <len (grid [row ]):
                    self.btl_cmd =grid [row ][new_col ]
        if key [K_RETURN ]or key [K_z ]:
            ent =True 
        win_w =460
        line_h =32 
        win_h =line_h *len (grid )+20 
        if getattr (self ,"btl_bg_rect",None ):
            bg_left ,bg_top ,bg_w ,bg_h =self.btl_bg_rect
            win_x =bg_left +bg_w -80 -win_w 
            win_y =bg_top +bg_h -20 -win_h 
        else :
            win_x =420
            win_y =720 -win_h -20 
        pygame .draw .rect (bg ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
        col_w =86
        for r, row_items in enumerate (grid ):
            y =win_y +12 +r *line_h 
            for c, idx in enumerate (row_items ):
                if idx is None:
                    continue
                arrow_x = win_x +20 +c *col_w 
                text_x =arrow_x +20 
                if self.btl_cmd == idx:
                    self.draw_text (bg ,"▶",arrow_x ,y ,fnt ,WHITE )
                text_col =GRAY if disabled_labels .get (idx ,False )else WHITE
                self.draw_text (bg ,labels [idx ],text_x ,y ,fnt ,text_col )
        return ent 

    # 戦闘メッセージ欄を空に戻す
    def init_message (self ):
        for i in range (10 ):
            self.message [i ]=""

    # 戦闘メッセージ欄の空き行へ新しいメッセージを追加し、満杯なら古い行を詰める
    def set_message (self ,msg ):
        for i in range (10 ):
            if self.message [i ]=="":
                self.message [i ]=msg 
                return 
        for i in range (9 ):
            self.message [i ]=self.message [i +1 ]
        self.message [9 ]=msg 

    # 敵種・ボスモード・状態に応じた敵ターン行動を選択し、効果を適用する
    def emy_action (self ,bg ):
        action =True 
        self.emy_defence =False
        if self.emy_typ ==4 or self.emy_typ ==115 or self.emy_typ ==121:
            force_powup =self.emy_typ in {115, 121} and self.enemy_powup_fail_count >=4
            if force_powup or random .random ()>0.7 :
                self.emy_powup ={4:2 ,115:15 ,121:5 }[self.emy_typ ]
                self.emy_powup_new_this_turn =True
                self.set_message ("　敵は　力をためた！")
                self.se [11 ].play ()
                self.enemy_powup_fail_count =0
            elif self.emy_typ ==115 or self.emy_typ ==121:
                self.emy_defence =True
                self.enemy_powup_fail_count +=1
                self.set_message ("　敵は　からだをかためた！")
                self.se [14 ].play ()
            action =False 
        if self.emy_typ ==5:
            give = self.emy_lev + random .randint (1 ,5)
            give = min(give, self.pl_magmax - self.pl_mag)
            self.set_message (f"　魔力を　{give}　付与された")
            self.pl_mag =self.pl_mag +give 
            action =False 
        if self.emy_typ ==112:
            suck = 104 + random .randint (1 ,12 )
            suck = min(suck, self.pl_mag)
            self.set_message (f"　魔力を　{suck}　吸収された")
            self.pl_mag =self.pl_mag -suck 
            action =False 
        if self.emy_typ ==6 :
            if random .random ()>0.5 :
                self.emy_life =0 #表示を消去
                self.idx =236 
                self.tmr =0 
            action =False 
        if self.emy_typ ==7 or self.boss_mode == "ice":
            cure = self.emy_lifemax //{7:10, 118:100, 122:130}[self.emy_typ] +random.randint (0, 10)
            cure = min (cure ,self.emy_lifemax -self.emy_life )
            if cure >0 :
                self.set_message ("　敵の回復 +{}".format (cure ))
                self.se [2 ].play ()
                self.emy_life =min (self.emy_life +cure ,self.emy_lifemax )
                action =False 
        if self.emy_typ ==8 or self.emy_typ ==111:
            force_poison =self.enemy_poison_fail_count >=7
            if force_poison or random .random ()>{8:0.3, 111:0.84}[self.emy_typ]:
                self.poison ={8:1, 111:2}[self.emy_typ]
                self.poison_new_this_turn =True
                self.set_message ("　毒を　くらった！")
                self.se [12 ].play ()
                self.enemy_poison_fail_count =0
                action =False 
            else :
                self.enemy_poison_fail_count +=1
        return action 

    # メインループで入力取得、idx状態遷移、描画、戦闘/イベント処理を実行する
    def run (self ):
        dmg =0 
        lif_p =0 
        str_p =0 

        pygame .init ()
        pygame .display .set_caption ("One hour Dungeon")
        screen =pygame .display .set_mode ((0 ,0 ),FULLSCREEN )
        font =self.get_font (25 )
        fontS =self.get_font (18 )

        se =load_sounds (self.path )# 効果音とジングル
        self.se = se
        self.apply_audio_volumes ()
        buffered_keys =set ()
        pressed_keys =set ()
        press_sequence =0

        # 次のゲーム更新を待つ間もイベントを取得し、短い押下を保持する。
        def poll_input_events ():
            nonlocal press_sequence
            for event in pygame .event .get ():
                if event .type ==QUIT :
                    pygame .quit ()
                    sys .exit ()
                if event .type in (KEYDOWN ,KEYUP ):
                    was_down =event .key in pressed_keys
                    if event .type ==KEYDOWN :
                        pressed_keys .add (event .key )
                    else :
                        pressed_keys .discard (event .key )
                    direction =next ((direction for direction ,keys in DIRECTION_KEY_GROUPS if event .key in keys),None )
                    if direction and event .type ==KEYDOWN and not was_down:
                        press_sequence +=1
                        press_id =press_sequence
                        self.direction_active_presses [event .key ]=press_id
                        self.direction_pending .append ({"direction":direction ,"key_code":event .key ,"press_id":press_id })
                    elif direction and event .type ==KEYUP:
                        self.direction_active_presses .pop (event .key ,None )
                    if event .type ==KEYDOWN :
                        buffered_keys .add (event .key )

        while True :
            frame_start =time .monotonic ()
            poll_input_events ()
            self.tmr =self.tmr +1 
            key =BufferedKeyState (pygame .key .get_pressed (),buffered_keys )
            self.update_direction_input (key )
            accept =K_RETURN in buffered_keys or K_z in buffered_keys or (key [K_RETURN ]and not self.prev_return )or (key [K_z ]and not self.prev_z )

            if self.idx ==0 :# タイトル画面
                if self.tmr ==1 :
                    self.extra_stage =0
                    self.truth_fragment =0
                    self.truth_fragment_floors = set()
                    self.floor_warp_floors ={1}
                    self.truth_fragment_collected_current_floor = False
                    self.wall_book_read_floors =set()
                    self.heirloom_pendant =1
                    self.empty_can =0
                    self.tool_food =0
                    self.tool_magic_water =0
                    self.tool_magic_seed =0
                    self.tool_growth =0
                    self.tool_sword_polish =0
                    self.tool_shield_harden =0
                    self.tool_armor_patch =0
                    self.tool_warp =0
                    self.item_popup_text =""
                    self.truth_fragment_drop_battle =False
                    self.growth_essence_drop_battle =False
                    self.save_from_ending_extra =False
                    self.ending_save_choice_input_lock =False
                    self.show_thanks_after_recollection =False
                    self.reset_enemy_battle_params ()
                    self.pl_burn_turns =0
                    self.floor_transition_target =None
                    self.tool_weapon_choice_active =False
                    self.tool_weapon_choice_cmd =0
                    self.tool_weapon_choice_targets =[]
                    self.tool_weapon_choice_tool_id =""
                    self.tool_weapon_choice_prompt =""
                    self.tool_warp_choice_active =False
                    self.tool_warp_choice_cmd =0
                    if self.keep_title_bgm_on_next_title:
                        self.keep_title_bgm_on_next_title = False
                    else:
                        self.play_music_file ("bgm_title.mp3")
                    self.title_mode = 0
                screen .fill (BLACK )
                title_rect =self.blit_scaled_bg (screen ,self.imgTitle )
                if self.title_mode == 0:
                    options = TITLE_MAIN_OPTIONS
                    selected = self.title_cmd
                    if self.input_up(key)and self.title_cmd >0 :
                        self.title_cmd -=1 
                    if self.input_down(key)and self.title_cmd <len (options )-1 :
                        self.title_cmd +=1 
                    if accept:
                        if self.title_cmd ==0 :
                            self.title_mode =2
                            self.difficulty_cmd =0
                        elif self.title_cmd ==1 :
                            self.title_mode = 1
                        elif self.title_cmd ==2 :
                            self.title_mode =3
                            self.music_cmd =0
                            self.music_playing_file =""
                        elif self.title_cmd ==3 :
                            pygame .quit ()
                            sys .exit ()
                elif self.title_mode ==1:
                    if key [K_x ]or key [K_BACKSPACE ]:
                        self.title_mode = 0
                        options = TITLE_MAIN_OPTIONS
                        selected = self.title_cmd
                    else:
                        options =self.save_slot_labels ()
                        selected = self.save_cmd
                        if self.input_up(key)and self.save_cmd >0 :
                            self.save_cmd -=1 
                        if self.input_down(key)and self.save_cmd <2 :
                            self.save_cmd +=1 
                        if accept:
                            self.load_game_data (self.save_cmd )
                elif self.title_mode ==3:
                    if key [K_x ]or key [K_BACKSPACE ]:
                        self.title_mode =0
                        if self.music_playing_file not in ("" ,"bgm_title.mp3"):
                            self.play_music_file ("bgm_title.mp3")
                        self.music_playing_file =""
                        options =TITLE_MAIN_OPTIONS
                        selected =self.title_cmd
                    else:
                        options =[]
                        for entry in self.music_entries:
                            if entry ["file"] in self.unlocked_music:
                                label =entry ["label"]
                                if self.music_playing_file ==entry ["file"]:
                                    label ="♪ " +label
                            else:
                                label ="？"
                            options .append (label )
                        if self.music_cmd >=len (options ):
                            self.music_cmd =max (0 ,len (options )-1 )
                        selected =self.music_cmd
                        if self.input_up(key)and self.music_cmd >0 :
                            self.music_cmd -=1
                        if self.input_down(key)and self.music_cmd <len (options )-1 :
                            self.music_cmd +=1
                        if accept and self.music_entries and self.music_entries [self.music_cmd]["file"] in self.unlocked_music:
                            self.music_playing_file =self.music_entries [self.music_cmd]["file"]
                            self.play_music_file (self.music_playing_file )
                else:
                    if key [K_x ]or key [K_BACKSPACE ]:
                        self.title_mode =0
                        options =TITLE_MAIN_OPTIONS
                        selected =self.title_cmd
                    else:
                        options =["ノーマル", "ハード"]
                        selected =self.difficulty_cmd
                        if self.input_up(key)and self.difficulty_cmd >0 :
                            self.difficulty_cmd -=1
                        if self.input_down(key)and self.difficulty_cmd <len (options )-1 :
                            self.difficulty_cmd +=1
                        if accept:
                            self.mode ="normal" if self.difficulty_cmd ==0 else "hard"
                            self.prologue_input_lock =True
                            self.idx =10
                            self.tmr =0
                rows = len (options )
                line_h =32 
                if self.title_mode ==1:
                    win_w =460
                elif self.title_mode ==3:
                    win_w =560
                else:
                    win_w =360
                win_h =rows *line_h +20 
                screen_w ,screen_h =screen .get_size ()
                win_x =(screen_w -win_w )//2 
                title_top =title_rect [1 ]
                title_h =title_rect [3 ]
                anchor_y =title_top +int (title_h *0.7 )
                win_y =anchor_y -win_h //2 
                if self.title_mode ==3:
                    win_y =max (20 ,min (win_y ,screen_h -win_h -45 ))
                title_win = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
                title_win.fill((0, 0, 0, 200))
                screen.blit(title_win, [win_x, win_y])
                for i, label in enumerate (options ):
                    y = int(win_y + win_h//2 - ((rows-1) *0.5)* line_h + i * line_h) - 10
                    x = win_x +win_w //2 -fontS .size (label )[0 ]//2
                    if i == selected :
                        self.draw_text (screen ,"▶",x - 25 ,y ,fontS ,WHITE )
                    color =GRAY if self.title_mode ==3 and label =="？" else WHITE
                    self.draw_text (screen ,label ,x ,y ,fontS ,color )
                if self.title_mode ==3:
                    guide ="Z/Enter 再生　X/Back 戻る"
                    self.draw_text (screen ,guide ,win_x +win_w //2 -fontS .size (guide )[0 ]//2 ,win_y +win_h +10 ,fontS ,WHITE )

            elif self.idx ==10 :# プロローグ
                self.draw_prologue (screen ,fontS ,key )

            elif self.idx ==30 :#メニュー
                self.draw_dungeon (screen ,fontS )
                if self.menu_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.menu_back_lock = False
                if self.menu_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.menu_accept_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.menu_back_lock:
                    self.idx =100 
                    self.tmr =0 
                else:
                    ent = self.menu_command (screen ,fontS ,key )
                    if self.menu_accept_lock:
                        ent = False
                    if ent == True :
                        if self.menu_cmd ==0 :#tools
                            self.tool_back_lock =True
                            self.tool_accept_lock = True
                            self.tool_confirm_active = False
                            self.tool_confirm_cmd = 0
                            self.tool_growth_choice_active = False
                            self.tool_growth_choice_cmd = 0
                            self.tool_weapon_choice_active = False
                            self.tool_weapon_choice_cmd = 0
                            self.tool_weapon_choice_targets = []
                            self.tool_weapon_choice_tool_id = ""
                            self.tool_weapon_choice_prompt = ""
                            self.tool_warp_choice_active =False
                            self.tool_warp_choice_cmd =0
                            self.tool_notice_text = ""
                            self.tool_notice_timer = 0
                            self.tool_cmd = 0
                            self.tool_desc_tool_id =""
                            self.tool_desc_char_count =0
                            self.tool_desc_last_tick =0
                            self.idx =34
                            self.tmr =0
                        elif self.menu_cmd ==1 :#図鑑
                            self.zukan_menu_cmd =0
                            self.zukan_kind =0
                            self.zukan_cursor =0
                            self.zukan_detail =0
                            self.zukan_accept_lock = True
                            self.idx =31
                            self.tmr =0
                        elif self.menu_cmd ==2 :#equip
                            self.equip_cursor =0
                            self.equip_back_lock =True
                            self.equip_accept_lock =True
                            self.idx =35
                            self.tmr =0
                        elif self.menu_cmd ==3 :#settings
                            self.settings_cmd =0
                            self.settings_back_lock =True
                            self.settings_accept_lock =True
                            self.idx =36
                            self.tmr =0
                        elif self.menu_cmd ==4 :#go_title
                            self.confirm_cmd =0 
                            self.title_confirm_lock = True
                            self.idx =60 
                            self.tmr =0 

            elif self.idx ==31 :# 図鑑カテゴリ選択
                self.draw_dungeon (screen ,fontS )
                if self.zukan_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.zukan_back_lock = False
                if self.zukan_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.zukan_accept_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.zukan_back_lock:
                    self.zukan_back_lock = True
                    self.menu_back_lock = True
                    self.idx =30
                    self.tmr =0
                else:
                    ent = self.zukan_category_command (screen ,fontS ,key )
                    if self.zukan_accept_lock:
                        ent = False
                    if ent:
                        if self.zukan_menu_cmd ==2:
                            self.book_cmd =0
                            self.zukan_accept_lock =True
                            self.idx =38
                            self.tmr =0
                        elif self.zukan_menu_cmd ==3:
                            self.prologue_input_lock =True
                            self.zukan_accept_lock = True
                            self.idx =37
                            self.tmr =0
                        else:
                            self.zukan_kind = self.zukan_menu_cmd
                            self.zukan_cursor =0
                            self.zukan_detail =0
                            self.zukan_accept_lock = True
                            self.idx =32
                            self.tmr =0

            elif self.idx ==32 :# 図鑑グリッド
                self.draw_dungeon (screen ,fontS )
                if self.zukan_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.zukan_back_lock = False
                if self.zukan_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.zukan_accept_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.zukan_back_lock:
                    self.zukan_back_lock = True
                    self.idx =31
                    self.tmr =0
                else:
                    ent = self.zukan_grid_command (screen ,fontS ,key )
                    if self.zukan_accept_lock:
                        ent = False
                    if ent:
                        cols ,rows ,count ,_ =self.get_zukan_layout ()
                        if 0 <=self.zukan_cursor <count:
                            if self.zukan_kind ==0 :
                                if not self.is_enemy_encountered_for_zukan (self.zukan_cursor ):
                                    self.zukan_accept_lock = True
                                else:
                                    self.zukan_detail =self.zukan_cursor
                                    self.zukan_detail_move_lock =False
                                    self.zukan_accept_lock = True
                                    self.idx =33
                                    self.tmr =0

            elif self.idx ==33 :# 図鑑詳細（敵のみ）
                self.draw_dungeon (screen ,fontS )
                self.draw_zukan_detail (screen ,fontS )
                if self.zukan_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.zukan_back_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.zukan_back_lock:
                    self.zukan_back_lock = True
                    self.idx =32
                    self.tmr =0
                else:
                    if self.zukan_detail_move_lock:
                        if not (self.input_left (key )or self.input_right (key )):
                            self.zukan_detail_move_lock =False
                    elif self.input_left (key ):
                        prev_idx =self.find_zukan_detail_neighbor (-1 )
                        if prev_idx >=0:
                            self.zukan_detail =prev_idx
                        self.zukan_detail_move_lock =True
                    elif self.input_right (key ):
                        next_idx =self.find_zukan_detail_neighbor (1 )
                        if next_idx >=0:
                            self.zukan_detail =next_idx
                        self.zukan_detail_move_lock =True

            elif self.idx ==37 :# 記録メニューからのプロローグ再生
                self.draw_prologue_replay (screen ,fontS ,key )

            elif self.idx ==38 :# 資料一覧
                self.draw_dungeon (screen ,fontS )
                if self.zukan_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.zukan_back_lock = False
                if self.zukan_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.zukan_accept_lock = False
                entries =self.get_book_record_entries ()
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.zukan_back_lock:
                    self.zukan_back_lock = True
                    self.idx =31
                    self.tmr =0
                else:
                    ent =self.book_record_command (screen ,fontS ,key ,entries )
                    if self.zukan_accept_lock:
                        ent =False
                    if ent and len (entries )>0:
                        book_floor =entries [self.book_cmd ][0]
                        self.event_talk_lines =[str (line )for line in WALL_BOOK [book_floor ]]
                        self.event_talk_index =0
                        self.event_talk_char_count =0
                        self.event_talk_last_tick =pygame.time.get_ticks()
                        self.event_talk_return_idx =38
                        self.event_talk_return_tmr =0
                        self.zukan_accept_lock =True
                        self.idx =132
                        self.tmr =0

            elif self.idx ==34 :# どうぐ一覧
                self.draw_dungeon (screen ,fontS )
                self.draw_tool_inventory (screen ,fontS )
                if self.tool_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.tool_back_lock = False
                if self.tool_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.tool_accept_lock = False
                tool_entries =self.get_tool_entries ()
                if len (tool_entries )==0 :
                    self.tool_cmd =0
                elif self.tool_cmd >=len (tool_entries ):
                    self.tool_cmd =len (tool_entries )-1
                if self.tool_warp_choice_active:
                    warp_entries =self.get_warp_choice_entries ()
                    self.tool_warp_choice_cmd =max (0 ,min (self.tool_warp_choice_cmd ,len (warp_entries )-1 ))
                    if self.input_up(key)and self.tool_warp_choice_cmd >0 :
                        self.tool_warp_choice_cmd -=1
                    if self.input_down(key)and self.tool_warp_choice_cmd <len (warp_entries )-1 :
                        self.tool_warp_choice_cmd +=1
                    if (key [K_x ]or key [K_BACKSPACE ])and not self.tool_back_lock:
                        self.tool_back_lock =True
                        self.tool_warp_choice_active =False
                    elif accept and not self.tool_accept_lock:
                        self.apply_warp_choice ()
                        self.tool_accept_lock =True
                elif self.tool_weapon_choice_active:
                    if self.tool_weapon_choice_targets:
                        self.tool_weapon_choice_cmd =max (0 ,min (self.tool_weapon_choice_cmd ,len (self.tool_weapon_choice_targets )-1 ))
                        if not self.tool_weapon_choice_targets [self.tool_weapon_choice_cmd ].get ("can_upgrade",True ):
                            first_upgradable =self.find_first_upgradable_target_index (self.tool_weapon_choice_targets )
                            if first_upgradable >=0 :
                                self.tool_weapon_choice_cmd =first_upgradable
                    if self.input_up(key):
                        self.move_weapon_choice_cursor (-1 )
                    if self.input_down(key):
                        self.move_weapon_choice_cursor (1 )
                    if self.tool_weapon_choice_targets:
                        target =self.tool_weapon_choice_targets [self.tool_weapon_choice_cmd ]
                        maximum =self.get_weapon_upgrade_max (target )
                        self.tool_use_count =min (self.tool_use_count ,maximum )
                        if self.input_left(key):
                            self.tool_use_count =max (1 ,self.tool_use_count -1 )
                        if self.input_right(key):
                            self.tool_use_count =min (maximum ,self.tool_use_count +1 )
                    if (key [K_x ]or key [K_BACKSPACE ]) and not self.tool_back_lock:
                        self.tool_back_lock = True
                        self.tool_weapon_choice_active = False
                        self.tool_weapon_choice_targets = []
                        self.tool_weapon_choice_tool_id = ""
                        self.tool_weapon_choice_prompt = ""
                    elif accept and not self.tool_accept_lock:
                        if self.apply_weapon_upgrade ():
                            tool_entries =self.get_tool_entries ()
                            if len (tool_entries )==0 :
                                self.tool_cmd =0
                            elif self.tool_cmd >=len (tool_entries ):
                                self.tool_cmd =len (tool_entries )-1
                            self.tool_weapon_choice_active = False
                            self.tool_weapon_choice_targets = []
                            self.tool_weapon_choice_tool_id = ""
                            self.tool_weapon_choice_prompt = ""
                            self.tool_accept_lock = True
                elif self.tool_growth_choice_active:
                    if self.input_up(key)and self.tool_growth_choice_cmd >0 :
                        self.tool_growth_choice_cmd -=1
                    if self.input_down(key)and self.tool_growth_choice_cmd <2 :
                        self.tool_growth_choice_cmd +=1
                    if (key [K_x ]or key [K_BACKSPACE ]) and not self.tool_back_lock:
                        self.tool_back_lock = True
                        self.tool_growth_choice_active = False
                    elif accept and not self.tool_accept_lock:
                        if self.tool_growth_choice_cmd ==0 :
                            self.use_growth_essence ("life")
                        elif self.tool_growth_choice_cmd ==1 :
                            self.use_growth_essence ("str")
                        else :
                            self.use_growth_essence ("mag")
                        tool_entries =self.get_tool_entries ()
                        if len (tool_entries )==0 :
                            self.tool_cmd =0
                        elif self.tool_cmd >=len (tool_entries ):
                            self.tool_cmd =len (tool_entries )-1
                        self.tool_growth_choice_active = False
                        self.tool_accept_lock = True
                elif self.tool_confirm_active:
                    if self.input_up(key)and self.tool_confirm_cmd >0 :
                        self.tool_confirm_cmd -=1 
                    if self.input_down(key)and self.tool_confirm_cmd <1 :
                        self.tool_confirm_cmd +=1 
                    if self.tool_confirm_cmd ==0 and tool_entries:
                        if self.input_left(key):
                            self.tool_use_count =max (1 ,self.tool_use_count -1 )
                        if self.input_right(key):
                            maximum =self.get_recovery_tool_max (tool_entries [self.tool_cmd ]["id"])
                            self.tool_use_count =min (maximum ,self.tool_use_count +1 )
                    if (key [K_x ]or key [K_BACKSPACE ]) and not self.tool_back_lock:
                        self.tool_back_lock = True
                        self.tool_confirm_active = False
                    elif accept and not self.tool_accept_lock:
                        if self.tool_confirm_cmd ==0 and len (tool_entries )>0 and tool_entries [self.tool_cmd ]["usable"]:
                            selected_tool_id =tool_entries [self.tool_cmd ]["id"]
                            self.use_selected_tool (selected_tool_id ,self.tool_use_count)
                            tool_entries =self.get_tool_entries ()
                            if len (tool_entries )==0 :
                                self.tool_cmd =0
                            elif self.tool_cmd >=len (tool_entries ):
                                self.tool_cmd =len (tool_entries )-1
                        self.tool_confirm_active = False
                        self.tool_accept_lock = True
                else:
                    if (key [K_x ]or key [K_BACKSPACE ]) and not self.tool_back_lock:
                        self.tool_back_lock = True
                        self.menu_back_lock = True
                        self.idx =30
                        self.tmr =0
                    else:
                        if self.input_up(key)and self.tool_cmd >0 :
                            self.tool_cmd -=1 
                        if self.input_down(key)and len (tool_entries )>0 and self.tool_cmd <len (tool_entries )-1 :
                            self.tool_cmd +=1 
                        if accept and not self.tool_accept_lock and len (tool_entries )>0:
                            if tool_entries [self.tool_cmd ]["usable"]:
                                selected_tool_id =tool_entries [self.tool_cmd ]["id"]
                                if selected_tool_id =="growth_essence":
                                    self.tool_growth_choice_active =True
                                    self.tool_growth_choice_cmd =0
                                    self.tool_accept_lock =True
                                elif selected_tool_id in ("sword_polish","shield_harden","armor_patch"):
                                    if self.start_weapon_upgrade_choice (selected_tool_id ):
                                        self.tool_accept_lock =True
                                elif selected_tool_id =="warp":
                                    self.tool_warp_choice_active =True
                                    self.tool_warp_choice_cmd =len (self.get_warp_choice_entries ())-1
                                    self.tool_accept_lock =True
                                elif self.get_recovery_tool_max (selected_tool_id )==0:
                                    self.show_tool_notice ("これ以上　回復する必要はありません")
                                    self.tool_accept_lock =True
                                else:
                                    self.tool_confirm_active = True
                                    self.tool_confirm_cmd = 0
                                    self.tool_use_count = 1
                                    self.tool_accept_lock = True

            elif self.idx ==35 :# 装備変更
                self.draw_dungeon (screen ,fontS )
                self.handle_equip_screen_input (screen ,fontS ,key ,back_idx =30 ,back_tmr =0 ,set_menu_back =True )

            elif self.idx ==36 :# 設定変更
                self.draw_dungeon (screen ,fontS )
                if self.settings_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.settings_back_lock = False
                if self.settings_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.settings_accept_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.settings_back_lock:
                    self.settings_back_lock = True
                    self.menu_back_lock = True
                    self.idx =30
                    self.tmr =0
                else:
                    ent =self.settings_command (screen ,fontS ,key )
                    if self.settings_accept_lock:
                        ent =False
                    if ent and len (self.get_auto_equip_settings ())>0 :
                        setting =self.get_auto_equip_settings ()[self.settings_cmd ]
                        attr =setting ["attr"]
                        if setting .get ("type")=="level":
                            next_level =self.clamp_volume_level (getattr (self ,attr ,5 ))+1
                            if next_level >5 :
                                next_level =1
                            setattr (self ,attr ,next_level )
                            self.apply_audio_volumes ()
                        elif not setting .get ("enabled",True ):
                            pass
                        else:
                            setattr (self ,attr ,not getattr (self ,attr ,False ))
                        self.settings_accept_lock =True

            elif self.idx ==40 :#セーブデータ選択
                if self.save_from_ending_extra:
                    screen .fill (BLACK )
                else:
                    self.draw_dungeon (screen ,fontS )
                if self.save_command (screen ,fontS ,key )==True :
                    self.confirm_cmd =0 
                    self.save_confirm_lock = True
                    self.idx =50 
                    self.tmr =0 
                if key [K_x ]==1 or key [K_BACKSPACE ]==1 :
                    if self.save_from_stair:
                        self.save_from_stair = False
                        self.stair_choice_input_lock = True
                        self.idx =111 
                        self.tmr =0 
                    elif self.save_from_boss_talk:
                        self.save_from_boss_talk =False
                        self.boss_talk_choice_cmd =1
                        self.boss_talk_choice_input_lock =True
                        self.idx =113
                        self.tmr =0
                    elif self.save_from_ending_extra:
                        self.idx =89
                        self.tmr =0
                        self.ending_save_choice_input_lock =True
                    else:
                        self.menu_back_lock = True
                        self.idx =30 

            elif self.idx ==50 :#確認とセーブ
                if self.save_from_ending_extra:
                    screen .fill (BLACK )
                else:
                    self.draw_dungeon (screen ,fontS )
                d =self.make_current_save_data ()
                if key [K_x ]==1 or key [K_BACKSPACE ]==1 :
                    self.load_accept_lock = True
                    self.idx =40
                    self.tmr =0
                if self.floorlist [self.save_cmd ]>0 :
                    if self.save_confirm_lock:
                        if not (key [K_RETURN ]or key [K_z ]):
                            self.save_confirm_lock = False
                    options = ["Yes", "No"]
                    if self.input_up(key)and self.confirm_cmd >0 :
                        self.confirm_cmd -=1 
                    if self.input_down(key)and self.confirm_cmd <len (options )-1 :
                        self.confirm_cmd +=1 
                    confirm_yes = False
                    confirm_no = False
                    if key [K_y ]==1 :
                        confirm_yes = True
                    if key [K_n ]==1 :
                        confirm_no = True
                    if (key [K_RETURN ]or key [K_z ]) and not self.save_confirm_lock:
                        if self.confirm_cmd ==0 :
                            confirm_yes = True
                        else :
                            confirm_no = True
                    win_w =360 
                    line_h =32 
                    win_h =line_h *(len (options )+1 )+20 
                    screen_w ,screen_h =screen .get_size ()
                    win_x =(screen_w -win_w )//2 
                    win_y =(screen_h -win_h )//2 
                    pygame .draw .rect (screen ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
                    self.draw_text (screen ,"上書きしますか？",win_x +30 ,win_y +10 ,fontS ,WHITE )
                    for i, label in enumerate (options ):
                        y =win_y +10 +line_h *(i +1 )
                        if self.confirm_cmd ==i :
                            self.draw_text (screen ,"▶",win_x +20 ,y ,fontS ,WHITE )
                        self.draw_text (screen ,label ,win_x +50 ,y ,fontS ,WHITE )
                    if confirm_yes :
                        if self.save_from_ending_extra:
                            with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                                json .dump (d ,f )
                            se [8 ].play ()
                            self.floorlist [self.save_cmd ]=self.floor
                            self.modelist [self.save_cmd ]=self.mode
                            self.extralist [self.save_cmd ]=self.extra_stage
                            self.save_from_ending_extra =False
                            self.load_accept_lock =True
                            self.idx =88
                            self.tmr =0
                        elif self.save_from_boss_talk:
                            with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                                json .dump (d ,f )
                            se [8 ].play ()
                            self.floorlist [self.save_cmd ]=self.floor
                            self.modelist [self.save_cmd ]=self.mode
                            self.extralist [self.save_cmd ]=self.extra_stage
                            self.save_from_boss_talk =False
                            self.load_accept_lock =True
                            self.init_boss_talk ()
                            self.idx =130
                            self.boss =1
                            self.tmr =0
                        elif self.save_from_stair:
                            self.stair_save_slot = self.save_cmd
                            self.idx =110
                            self.tmr =0
                        else:
                            with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                                json .dump (d ,f )
                            se [8 ].play ()
                            self.floorlist [self.save_cmd ]=self.floor 
                            self.modelist [self.save_cmd ]=self.mode
                            self.extralist [self.save_cmd ]=self.extra_stage
                            self.load_accept_lock = True
                            self.idx =40 
                    if confirm_no :
                        self.load_accept_lock = True
                        self.idx =40 
                else :
                    if self.save_from_ending_extra:
                        with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                            json .dump (d ,f )
                        se [8 ].play ()
                        self.floorlist [self.save_cmd ]=self.floor
                        self.modelist [self.save_cmd ]=self.mode
                        self.extralist [self.save_cmd ]=self.extra_stage
                        self.save_from_ending_extra =False
                        self.load_accept_lock =True
                        self.idx =88
                        self.tmr =0
                    elif self.save_from_boss_talk:
                        with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                            json .dump (d ,f )
                        se [8 ].play ()
                        self.floorlist [self.save_cmd ]=self.floor
                        self.modelist [self.save_cmd ]=self.mode
                        self.extralist [self.save_cmd ]=self.extra_stage
                        self.save_from_boss_talk =False
                        self.load_accept_lock =True
                        self.init_boss_talk ()
                        self.idx =130
                        self.boss =1
                        self.tmr =0
                    elif self.save_from_stair:
                        self.stair_save_slot = self.save_cmd
                        self.idx =110 
                        self.tmr =0 
                    else:
                        with open (self.path +"/savedata/data{}.json".format (self.save_cmd +1 ),"w")as f :
                            json .dump (d ,f )
                        se [8 ].play ()
                        self.floorlist [self.save_cmd ]=self.floor 
                        self.modelist [self.save_cmd ]=self.mode
                        self.extralist [self.save_cmd ]=self.extra_stage
                        self.load_accept_lock = True
                        self.idx =40 

            elif self.idx ==60 :#タイトルへ
                self.draw_dungeon (screen ,fontS )
                options = ["Yes", "No"]
                msg_lines = [
                    "セーブしていないデータは",
                    "消えてしまいますが、",
                    "タイトル画面に戻りますか？",
                ]
                if self.title_confirm_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.title_confirm_lock = False
                if self.input_up(key)and self.confirm_cmd >0 :
                    self.confirm_cmd -=1 
                if self.input_down(key)and self.confirm_cmd <len (options )-1 :
                    self.confirm_cmd +=1 
                if key [K_BACKSPACE ]or key [K_x ]:
                    self.menu_back_lock = True
                    self.idx =30 
                    self.tmr =0 
                if (key [K_RETURN ]or key [K_z ]) and not self.title_confirm_lock:
                    if self.confirm_cmd ==0 :
                        pygame .mixer .music .stop ()
                        self.idx =0 
                        self.tmr =0 
                    else :
                        self.menu_accept_lock = True
                        self.idx =30 
                        self.tmr =0 
                win_w =360 
                line_h =32 
                win_h =line_h *(len (options )+len (msg_lines ))+20 
                screen_w ,screen_h =screen .get_size ()
                win_x =(screen_w -win_w )//2 
                win_y =(screen_h -win_h )//2 
                pygame .draw .rect (screen ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
                for i, line in enumerate (msg_lines ):
                    y =win_y +10 +i *line_h 
                    self.draw_text (screen ,line ,win_x +20 ,y ,fontS ,WHITE )
                base_y =win_y +10 +line_h *len (msg_lines )
                for i, label in enumerate (options ):
                    y =base_y +i *line_h 
                    if self.confirm_cmd ==i :
                        self.draw_text (screen ,"▶",win_x +20 ,y ,fontS ,WHITE )
                    self.draw_text (screen ,label ,win_x +50 ,y ,fontS ,WHITE )

            elif self.idx ==82 :# エピローグ
                if self.draw_epilogue (screen ,fontS ,key ):
                    self.show_thanks_after_recollection =True
                    self.idx =84
                    self.tmr =0 

            elif self.idx ==83 :# エピローグ後メッセージ
                before_idx =self.idx
                self.draw_epilogue_thanks_scene (screen ,font )
                if before_idx ==83 and self.idx ==89:
                    self.confirm_cmd =0
                    self.ending_save_choice_input_lock =True

            elif self.idx ==84 :# ラスボス会話後フェードアウト
                self.draw_dungeon (screen ,fontS )
                fade_frames =20
                alpha =min (255 ,int (255 *self.tmr /fade_frames ))
                fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                fade .fill ((0 ,0 ,0 ,alpha ))
                screen .blit (fade ,[0 ,0 ])
                if self.tmr >=fade_frames :
                    self.recollection_stage =0
                    self.idx =85
                    self.tmr =0

            elif self.idx ==85 :# 回想（floor0〜9）
                if self.tmr ==1 :
                    recollection_floor_index =self.recollection_stage
                    recollection_floor_value =recollection_floor_index *10 +1
                    self.floor =recollection_floor_value
                    self.set_floor_assets (recollection_floor_index ,recollection_floor_value )
                    self.make_dungeon (ignore_fixed =True )
                    self.put_event ()
                self.draw_dungeon (screen ,fontS )
                self.draw_recollection_credits (screen ,fontS ,self.dungeon_view_rect )
                fade_len =8
                hold_len =8
                cycle_len =fade_len *2 +hold_len
                if self.tmr <=fade_len :
                    alpha =int (255 *(1 -self.tmr /fade_len ))
                elif self.tmr <=fade_len +hold_len :
                    alpha =0
                else:
                    alpha =int (255 *(self.tmr -(fade_len +hold_len ))/fade_len )
                alpha =max (0 ,min (255 ,alpha ))
                if alpha >0 :
                    fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                    fade .fill ((0 ,0 ,0 ,alpha ))
                    screen .blit (fade ,[0 ,0 ])
                if self.tmr >=cycle_len :
                    self.recollection_stage +=1
                    if self.recollection_stage >=10 :
                        if self.show_thanks_after_recollection:
                            self.show_thanks_after_recollection =False
                            self.idx =83
                        else:
                            self.idx =88
                        self.tmr =0
                    else:
                        self.tmr =0

            elif self.idx ==89 :# エンディング後Extraセーブ確認
                screen .fill (BLACK )
                if self.ending_save_choice_input_lock:
                    self.ending_extra_save_choice_command (screen ,fontS ,key ,enable_input =False )
                    if not (self.input_direction(key)or key [K_RETURN ]or key [K_z ]or key [K_x ]or key [K_BACKSPACE ]):
                        self.ending_save_choice_input_lock =False
                else:
                    if self.ending_extra_save_choice_command (screen ,fontS ,key ):
                        if self.confirm_cmd ==0:
                            self.start_extra_stage (1 ,play_bgm =False )
                            self.save_from_ending_extra =True
                            self.load_accept_lock =True
                            self.idx =40
                        else:
                            self.idx =88
                        self.tmr =0

            elif self.idx ==88 :# タイトル遷移待機
                screen .fill (BLACK )
                if self.tmr >=5 :
                    self.keep_title_bgm_on_next_title = True
                    self.idx =0
                    self.tmr =0

            elif self.idx ==100 :# プレイヤーの移動
                self.move_player (key )
                self.draw_dungeon (screen ,fontS )
                view_rect =getattr (self ,"dungeon_view_rect",None )
                if view_rect :
                    view_left ,view_top ,view_w ,view_h =view_rect
                else :
                    view_left =0 
                    view_top =0 
                    view_w ,view_h =screen .get_size ()
                menu_label ="[M] メニュー"
                menu_x =view_left +view_w -int (view_w *0.1 )-fontS .size (menu_label )[0 ]
                self.draw_text (screen ,menu_label ,menu_x ,view_top +40 ,fontS ,WHITE )
                if self.dungeon [self.pl_y ][self.pl_x ]!=3 :
                    self.stair_prompted =False 
                elif self.is_stairs_locked ():
                    if not self.stair_prompted:
                        self.stair_prompted =True
                        self.init_item_event (kind ="locked_stairs",lines =["この階段は　まだ降りることができない"])
                        self.idx =131
                        self.tmr =0
                elif not self.stair_prompted:
                    self.stair_prompted =True 
                    self.stair_choice_cmd =0 
                    self.stair_choice_input_lock = True
                    self.idx =111 
                    self.tmr =0 
                if accept and self.pl_d == 0:
                    front_tile =self.get_front_tile_id ()
                    tx =self.pl_x
                    ty =self.pl_y -1
                    if front_tile ==8:
                        if self.floor ==100:
                            if self.true_episode_heard:
                                self.init_item_event (kind="true_episode_event_replay", lines=TRUE_EPISODE_TALK)
                            else:
                                self.init_item_event (kind="true_episode_event", lines=FLOOR100_EVENT_UNREADABLE_TALK)
                            self.idx =131
                            self.tmr =0
                        else:
                            self.init_event_talk ()
                            self.idx =132
                            self.tmr =0
                    elif front_tile ==14:
                        self.init_check_talk()
                        self.idx =132
                        self.tmr =0
                    elif front_tile ==15:
                        self.init_book_talk()
                        self.idx =132
                        self.tmr =0
                    elif front_tile ==13:
                        if self.tutorial_enabled and self.floor ==1:
                            stage =self.tutorial_stage_for_wall ((tx ,ty ))
                            if stage >0 and self.init_tutorial_talk (stage ):
                                self.idx =132
                                self.tmr =0
                            else:
                                self.init_info_talk()
                                self.idx =132
                                self.tmr =0
                        else:
                            self.init_info_talk()
                            self.idx =132
                            self.tmr =0
                    elif front_tile ==7:
                        rule_floor =self.floor
                        fixed_item_wall =self.get_fixed_item_wall_event ((tx ,ty ))
                        if fixed_item_wall:
                            self.init_item_event (
                                kind =fixed_item_wall.get ("kind","item"),
                                reward_count =fixed_item_wall.get ("count",3)
                            )
                            self.idx =131
                            self.tmr =0
                        elif self.tutorial_enabled and self.floor ==1:
                            stage =self.tutorial_stage_for_wall ((tx ,ty ))
                            if stage >0 and self.init_tutorial_talk (stage ):
                                self.idx =132
                                self.tmr =0
                        elif rule_floor in ITEM_WALL_WEAPON_SET:
                            if self.has_weapon_set_for_floor (rule_floor ):
                                self.init_item_event (
                                    kind ="weapon_set_owned",
                                    lines =ITEM_WALL_WEAPON_SET_OWNED_TALK
                                )
                            else:
                                self.init_item_event (
                                    kind ="weapon_set",
                                    lines =ITEM_WALL_WEAPON_SET_TALK
                                )
                            self.idx =131
                            self.tmr =0
                        elif rule_floor >= 91 and not self.all_cocoons_cleared():
                            self.init_item_event (kind="blocked", lines=["魔物を……滅ぼしてくるのだ……"])
                            self.idx =131
                            self.tmr =0
                        else:
                            if 91 <= rule_floor <= 100:
                                self.init_item_event (kind="item", reward_count=5)
                            elif rule_floor %10 ==5:
                                self.init_item_event (kind="item_upgrade")
                            else:
                                self.init_item_event ()
                            self.idx =131
                            self.tmr =0
                if accept and self.get_front_tile_id ()==12:
                    self.boss_talk_choice_cmd =2
                    self.boss_talk_choice_input_lock = True
                    self.idx =113
                    self.tmr =0 

            elif self.idx ==111 :# 階段選択
                self.draw_dungeon (screen ,fontS )
                if self.stair_choice_input_lock:
                    self.stair_choice_command (screen ,fontS ,key ,enable_input =False )
                    if not (self.input_direction(key)or key [K_RETURN ]or key [K_z ]or key [K_x ]or key [K_BACKSPACE ]):
                        self.stair_choice_input_lock = False
                else:
                    if self.stair_choice_command (screen ,fontS ,key )==True :
                        if self.stair_choice_cmd ==0 :
                            self.save_from_stair = False
                            self.idx =110
                            self.tmr =0
                        elif self.stair_choice_cmd ==1 :
                            self.save_from_stair = True
                            self.load_accept_lock = True
                            self.idx =40
                            self.tmr =0
                        else:
                            self.save_from_stair = False
                            self.idx =100
                            self.tmr =0
                    if key [K_x ]or key [K_BACKSPACE ]:
                        self.save_from_stair = False
                        self.idx =100
                        self.tmr =0

            elif self.idx ==113 :# ボス会話前確認
                self.draw_dungeon (screen ,fontS )
                if self.boss_talk_choice_input_lock:
                    self.boss_talk_choice_command (screen ,fontS ,key ,enable_input =False )
                    if not (self.input_direction(key)or key [K_RETURN ]or key [K_z ]or key [K_x ]or key [K_BACKSPACE ]):
                        self.boss_talk_choice_input_lock = False
                else:
                    if self.boss_talk_choice_command (screen ,fontS ,key )==True :
                        if self.boss_talk_choice_cmd ==0 :
                            self.save_from_boss_talk =False
                            self.init_boss_talk ()
                            self.idx =130
                            self.boss =1
                            self.tmr =0
                        elif self.boss_talk_choice_cmd ==1 :
                            self.save_from_boss_talk =True
                            self.load_accept_lock =True
                            self.idx =40
                            self.tmr =0
                        else:
                            self.save_from_boss_talk =False
                            self.idx =100
                            self.tmr =0
                    if key [K_x ]or key [K_BACKSPACE ]:
                        self.idx =100
                        self.tmr =0

            elif self.idx ==110 :# 画面切り替え
                transition_black =self.boss_transition_mode
                transition_delta =self.floor_transition_delta if self.floor_transition_delta in (-1 ,0 ,1 )else 1
                transition_target =self.floor_transition_target
                if transition_black and self.tmr <=9 :
                    screen .fill (BLACK )
                else:
                    self.draw_dungeon (screen ,fontS )
                if self.floor_title_active and self.floor_title_pos :
                    disp_floor =self.floor
                    title_text =self.get_floor_display_text (disp_floor )
                    x ,y =self.floor_title_pos
                else:
                    if self.tmr <=5 :
                        disp_floor =transition_target if transition_target is not None else self.floor +transition_delta
                    else:
                        disp_floor =self.floor
                    title_text =self.get_floor_display_text (disp_floor )
                    screen_w ,screen_h =screen .get_size ()
                    x =screen_w //2 -font .size (title_text )[0 ]//2
                    y =screen_h //2 -font .get_height ()//2
                if 1 <=self.tmr and self.tmr <=5 :
                    alpha =int (255 *self.tmr /5 )
                    fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                    fade .fill ((0 ,0 ,0 ,alpha ))
                    screen .blit (fade ,[0 ,0 ])
                if self.tmr ==5 :
                    self.floor =max (1 ,transition_target if transition_target is not None else self.floor +transition_delta )
                    if transition_target is not None or self.floor %10 ==1 :
                        self.set_floor_assets_for_transition (self.floor )
                        next_bgm_path =self.path +"/sound/bgm_"+str ((self.floor -1) //10 )+".mp3"
                        if self.boss_transition_mode or next_bgm_path !=self.move_bgm_path or not pygame .mixer .music .get_busy ():
                            self.move_bgm_path =next_bgm_path
                            self.move_bgm_pos_ms =0 
                            self.move_bgm_start_time =time .time ()
                            self.unlock_music (os.path.basename (self.move_bgm_path ))
                            pygame .mixer .music .load (self.move_bgm_path )
                            pygame .mixer .music .play (-1 )
                    self.make_dungeon ()
                    self.put_event ()
                    if self.save_from_stair:
                        d =self.make_current_save_data ()
                        with open (self.path +"/savedata/data{}.json".format (self.stair_save_slot +1 ),"w")as f :
                            json .dump (d ,f )
                        se [8 ].play ()
                        self.floorlist [self.stair_save_slot ]=self.floor 
                        self.modelist [self.stair_save_slot ]=self.mode
                        self.extralist [self.stair_save_slot ]=self.extra_stage
                        self.save_from_stair = False
                        self.load_accept_lock = True
                if 6 <=self.tmr and self.tmr <=9 :
                    fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                    fade .fill ((0 ,0 ,0 ,255 ))
                    screen .blit (fade ,[0 ,0 ])
                if 10 <=self.tmr and self.tmr <=13 :
                    alpha =int (255 *(14 -self.tmr )/4 )
                    fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                    fade .fill ((0 ,0 ,0 ,alpha ))
                    screen .blit (fade ,[0 ,0 ])
                self.draw_text (screen ,title_text ,x ,y ,font ,WHITE )
                if self.tmr ==14 :
                    self.floor_title_active = False
                    self.floor_title_pos = None
                    self.boss_transition_mode = False
                    self.floor_transition_delta =1
                    self.floor_transition_target =None
                    self.idx =100

            elif self.idx ==120 :# アイテム入手もしくはトラップ
                self.draw_dungeon (screen ,fontS )
                if self.tmr ==1 :
                    x = win_x + win_w//2 - 42
                    y = title_top +int (title_h *0.4 )
                dialog = pygame.Surface((400, 100), pygame.SRCALPHA)
                dialog.fill((0, 0, 0, 100))
                screen.blit(dialog, [x-100, y-40])
                item_text =self.item_popup_text if self.item_popup_text else TRE_NAME [self.treasure ]
                if not self.item_popup_text and self.treasure in (0 ,1 ,2 ,3 ,4 ,5 ,6 ,7 ,8 ,9 ,11 ):
                    item_text =f"{item_text} x {self.item_reward_count}"
                self.draw_text (screen ,item_text ,x ,y ,font ,WHITE )
                if self.tmr ==10 :
                    self.item_popup_text =""
                    self.idx =100 

            elif self.idx ==130 :# ボス会話
                self.draw_dungeon (screen ,fontS )
                layout =self.get_dialog_window_layout (screen )
                self.draw_dialog_window (screen ,layout ,alpha =255 )
                visible ,self.boss_talk_index ,self.boss_talk_char_count ,self.boss_talk_last_tick =self.step_talk_text (
                    self.boss_talk_lines ,
                    self.boss_talk_index ,
                    self.boss_talk_char_count ,
                    self.boss_talk_last_tick
                )
                self.draw_dialog_text (screen ,fontS ,layout ,visible )
                self.draw_text (screen ,"[Z]/[Enter]",layout ["prompt_x"],layout ["prompt_y"],fontS ,WHITE )
                if accept:
                    before_index =self.boss_talk_index
                    self.boss_talk_index ,self.boss_talk_char_count ,self.boss_talk_last_tick ,_ =self.advance_talk_text (
                        self.boss_talk_lines ,
                        self.boss_talk_index ,
                        self.boss_talk_char_count ,
                        self.boss_talk_last_tick
                    )
                    if (before_index !=self.boss_talk_index and
                        self.boss_talk_kind == "init" and self.floor ==40 and before_index ==1 ):
                        se [2 ].play ()
                        self.pl_life =self.pl_lifemax 
                    if self.boss_talk_index >=len (self.boss_talk_lines ):
                        self.truth_fragment_drop_battle =False
                        if self.boss_talk_kind == "end":
                            self.replace_boss_with_stairs ()
                            self.boss_transition_mode =False
                            self.resume_dungeon_bgm ()
                            self.idx =100
                            self.tmr =0
                        else:
                            self.idx =200
                            self.tmr =0

            elif self.idx ==133 :# ラスボス会話
                self.draw_dungeon (screen ,fontS )
                layout =self.get_dialog_window_layout (screen )
                self.draw_dialog_window (screen ,layout ,alpha =255 )
                visible ,self.boss_talk_index ,self.boss_talk_char_count ,self.boss_talk_last_tick =self.step_talk_text (
                    self.boss_talk_lines ,
                    self.boss_talk_index ,
                    self.boss_talk_char_count ,
                    self.boss_talk_last_tick
                )
                self.draw_dialog_text (screen ,fontS ,layout ,visible )
                self.draw_text (screen ,"[Z]/[Enter]",layout ["prompt_x"],layout ["prompt_y"],fontS ,WHITE )
                if accept:
                    self.boss_talk_index ,self.boss_talk_char_count ,self.boss_talk_last_tick ,_ =self.advance_talk_text (
                        self.boss_talk_lines ,
                        self.boss_talk_index ,
                        self.boss_talk_char_count ,
                        self.boss_talk_last_tick
                    )
                    if self.boss_talk_index >=len (self.boss_talk_lines ):
                        if self.last_talk_mode == 2:
                            pygame .mixer .music .load (self.path +"/sound/bgm_title.mp3")
                            pygame .mixer .music .play (-1 )
                            self.idx =82 
                        else:
                            pygame .mixer .music .load (self.path +"/sound/bgm_title.mp3")
                            pygame .mixer .music .play (-1 )
                            self.idx =84 
                        self.tmr =0 

            elif self.idx ==134 :# TRUE_EPISODE後の記憶回想
                self.draw_true_episode_memory_scene (screen ,font )

            elif self.idx ==131 :# itemWallイベント
                self.draw_dungeon (screen ,fontS )
                layout =self.get_dialog_window_layout (screen )
                view_left =layout ["view_left"]
                view_top =layout ["view_top"]
                view_w =layout ["view_w"]
                view_h =layout ["view_h"]
                scale_x =layout ["scale_x"]
                scale_y =layout ["scale_y"]
                text_x =layout ["text_x"]
                text_y =layout ["text_y"]
                line_h =layout ["line_h"]
                prompt_x =layout ["prompt_x"]
                prompt_y =layout ["prompt_y"]
                dialog_alpha = 255
                if self.item_event_phase == 1:
                    dialog_alpha = 100
                self.draw_dialog_window (screen ,layout ,alpha =dialog_alpha )
                if self.item_event_kind == "true_episode_event":
                    if self.item_event_phase in (0, 2, 3):
                        finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                        if finished:
                            if self.item_event_phase == 0:
                                if self.truth_fragment >=100:
                                    self.item_talk_lines =FLOOR100_EVENT_USE_FRAGMENT_PROMPT
                                    self.item_talk_index =0
                                    self.item_talk_char_count =0
                                    self.item_talk_last_tick =pygame.time.get_ticks()
                                    self.item_choice =1
                                    self.item_event_phase =3
                                else:
                                    self.idx =100
                                    self.tmr =0
                            elif self.item_event_phase == 2:
                                self.true_episode_heard =True
                                self.start_true_episode_memory_scene ()
                            else:
                                self.item_choice =1
                                self.item_event_phase =1
                    elif self.item_event_phase == 1:
                        self.draw_dialog_text (screen ,fontS ,layout ,"\n".join (FLOOR100_EVENT_USE_FRAGMENT_PROMPT ))
                        options =["はい","いいえ"]
                        sel_line_h =max (1 ,int (25 *scale_y ))
                        box_h =max (1 ,int (15 *scale_y ))+sel_line_h *len (options )
                        box_w =max (1 ,int (280 *scale_x ))
                        box_x =view_left +int (520 *scale_x )
                        box_y =view_top +int (420 *scale_y )
                        arrow_x =view_left +int (540 *scale_x )
                        text_sel_x =view_left +int (560 *scale_x )
                        arrow_y =view_top +int (435 *scale_y )
                        pygame .draw .rect (screen ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
                        pygame .draw .rect (screen ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
                        for i, option in enumerate(options):
                            if i == self.item_choice:
                                self.draw_text (screen ,"▶",arrow_x ,arrow_y + i *sel_line_h ,fontS ,WHITE )
                            self.draw_text (screen ,option ,text_sel_x ,arrow_y + i *sel_line_h ,fontS ,WHITE )
                        if self.input_up(key)and self.item_choice >0 :
                            self.item_choice -=1
                        if self.input_down(key)and self.item_choice <1 :
                            self.item_choice +=1
                        if accept:
                            if self.item_choice ==0 :
                                self.item_talk_lines =TRUE_EPISODE_TALK
                                self.item_talk_index =0
                                self.item_talk_char_count =0
                                self.item_talk_last_tick =pygame.time.get_ticks()
                                self.item_event_phase =2
                            else:
                                self.idx =100
                                self.tmr =0
                elif self.item_event_kind in ("true_episode_event_replay","true_episode"):
                    finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                    if finished:
                        self.true_episode_heard = True
                        self.start_true_episode_memory_scene ()
                elif self.item_event_kind in ("blocked","locked_stairs","floor_warp_learned"):
                    finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                    if finished:
                        self.idx =100
                        self.tmr =0
                elif self.item_event_kind == "weapon_set":
                    finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                    if finished:
                        self.grant_weapon_set_for_floor (self.floor)
                        self.item_popup_text ="新たな装備"
                        self.dungeon [self.pl_y -1 ][self.pl_x ]=9
                        self.idx =120
                        self.tmr =0
                elif self.item_event_kind == "weapon_set_owned":
                    finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                    if finished:
                        self.dungeon [self.pl_y -1 ][self.pl_x ]=9
                        self.idx =100
                        self.tmr =0
                elif self.item_event_kind == "fairy_upgrade_gone":
                    finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                    if finished:
                        self.idx =100
                        self.tmr =0
                elif self.item_event_kind == "fairy_upgrade":
                    if self.item_event_phase in (0, 2):
                        finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                        if finished:
                            if self.item_event_phase == 0:
                                self.item_event_phase = 1
                            elif self.item_event_phase == 2:
                                self.idx =100
                                self.tmr =0
                        self.tmr =0
                    elif self.item_event_phase == 1:
                        targets =self.get_fairy_upgrade_targets ()
                        options =[target ["label"]for target in targets ]
                        sel_line_h =max (1 ,int (25 *scale_y ))
                        box_h =max (1 ,int (15 *scale_y ))+sel_line_h *len (options )
                        box_w =max (1 ,int (280 *scale_x ))
                        box_x =view_left +int (520 *scale_x )
                        box_y =view_top +int (420 *scale_y )
                        arrow_x =view_left +int (540 *scale_x )
                        text_sel_x =view_left +int (560 *scale_x )
                        arrow_y =view_top +int (435 *scale_y )
                        pygame .draw .rect (screen ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
                        pygame .draw .rect (screen ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
                        if not targets [self.item_choice ]["can_upgrade"]:
                            first_choice =self.get_first_fairy_upgrade_choice ()
                            if first_choice >=0 :
                                self.item_choice =first_choice
                        for i, option in enumerate(options):
                            if i == self.item_choice and targets [i ]["can_upgrade"]:
                                self.draw_text (screen ,"▶",arrow_x ,arrow_y + i *sel_line_h ,fontS ,WHITE )
                            text_col =WHITE if targets [i ]["can_upgrade"] else GRAY
                            self.draw_text (screen ,option ,text_sel_x ,arrow_y + i *sel_line_h ,fontS ,text_col )
                        if self.input_up(key):
                            idx =self.item_choice -1
                            while idx >=0 and not targets [idx ]["can_upgrade"]:
                                idx -=1
                            if idx >=0 :
                                self.item_choice =idx
                        if self.input_down(key):
                            idx =self.item_choice +1
                            while idx <len (targets )and not targets [idx ]["can_upgrade"]:
                                idx +=1
                            if idx <len (targets ):
                                self.item_choice =idx
                        if accept and self.item_reward is None:
                            if targets [self.item_choice ]["can_upgrade"]:
                                self.item_reward = self.item_choice
                        if self.item_reward is not None:
                            cap =self.get_fairy_upgrade_level_cap ()
                            attr =targets [self.item_reward ]["attr"]
                            before_lv =getattr (self ,attr )
                            after_lv =min (cap ,before_lv +1 )
                            setattr (self ,attr ,after_lv )
                            self.item_talk_lines = [f"神秘の力で　アイテムの効果が強まった。\n（レベル{before_lv +1}→レベル{after_lv +1}）"]
                            self.item_talk_index = 0
                            self.item_talk_char_count = 0
                            self.item_talk_last_tick = pygame.time.get_ticks()
                            self.item_event_phase = 2
                elif self.item_event_kind in ("item","item_upgrade"):
                    reward_entries =self.get_item_wall_rewards ()
                    if len (reward_entries )==0 :
                        self.idx =100
                        self.tmr =0
                    elif self.item_event_phase in (0, 2):
                        finished =self.step_item_event_talk (screen ,fontS ,layout ,accept )
                        if finished:
                            if self.item_event_phase == 0:
                                self.item_event_phase = 1
                            elif self.item_event_phase == 2:
                                selected =self.item_reward if self.item_reward is not None else self.item_choice
                                selected =max (0 ,min (selected ,len (reward_entries )-1 ))
                                self.treasure =reward_entries [selected ]["treasure"]
                                self.dungeon [self.pl_y -1 ][self.pl_x ]=9
                                self.idx =120
                        self.tmr =0 
                    elif self.item_event_phase == 1:
                        options =[entry ["label"]for entry in reward_entries ]
                        sel_line_h =max (1 ,int (25 *scale_y ))
                        box_h =max (1 ,int (15 *scale_y ))+sel_line_h *len (options )
                        box_w =max (1 ,int (280 *scale_x ))
                        box_x =view_left +int (520 *scale_x )
                        box_y =view_top +int (420 *scale_y )
                        arrow_x =view_left +int (540 *scale_x )
                        text_sel_x =view_left +int (560 *scale_x )
                        arrow_y =view_top +int (435 *scale_y )
                        pygame .draw .rect (screen ,BLACK ,[box_x ,box_y ,box_w ,box_h ])
                        pygame .draw .rect (screen ,WHITE ,[box_x ,box_y ,box_w ,box_h ],2 )
                        for i, option in enumerate(options):
                            if i == self.item_choice:
                                self.draw_text (screen ,"▶",arrow_x ,arrow_y + i *sel_line_h ,fontS ,WHITE )
                            self.draw_text (screen ,option ,text_sel_x ,arrow_y + i *sel_line_h ,fontS ,WHITE )
                        if self.input_up(key)and self.item_choice >0 :
                            self.item_choice -=1 
                        if self.input_down(key)and self.item_choice <len (options )-1 :
                            self.item_choice +=1 
                        if accept and self.item_reward is None:
                            self.item_reward =self.item_choice
                        if self.item_reward is not None:
                            selected =max (0 ,min (self.item_reward ,len (reward_entries )-1 ))
                            attr =reward_entries [selected ]["attr"]
                            self.add_inventory_count (attr ,self.item_reward_count )
                            self.item_talk_lines = ["よろしい。そなたに差し上げよう。"]
                            self.item_talk_index = 0
                            self.item_talk_char_count = 0
                            self.item_talk_last_tick = pygame.time.get_ticks()
                            self.item_event_phase = 2

            elif self.idx ==132 :# eventWall会話
                self.draw_dungeon (screen ,fontS )
                layout =self.get_dialog_window_layout (screen )
                self.draw_dialog_window (screen ,layout ,alpha =255 )
                visible ,self.event_talk_index ,self.event_talk_char_count ,self.event_talk_last_tick =self.step_talk_text (
                    self.event_talk_lines ,
                    self.event_talk_index ,
                    self.event_talk_char_count ,
                    self.event_talk_last_tick
                )
                self.draw_dialog_text (screen ,fontS ,layout ,visible )
                self.draw_text (screen ,"[Z]/[Enter]",layout ["prompt_x"],layout ["prompt_y"],fontS ,WHITE )
                if accept:
                    self.event_talk_index ,self.event_talk_char_count ,self.event_talk_last_tick ,_ =self.advance_talk_text (
                        self.event_talk_lines ,
                        self.event_talk_index ,
                        self.event_talk_char_count ,
                        self.event_talk_last_tick
                    )
                    if self.event_talk_index >=len (self.event_talk_lines ):
                        self.tutorial_active_stage =0
                        self.idx =self.event_talk_return_idx
                        self.tmr =self.event_talk_return_tmr
                        self.event_talk_return_idx =100
                        self.event_talk_return_tmr =0
                        if self.idx ==38:
                            self.zukan_accept_lock =True


            elif self.idx ==200 :# 戦闘開始
                if self.tmr ==1 :
                    self.start_battle_equip_session ()
                    self.growth_essence_drop_battle =False
                    self.powup =1
                    self.powup_new_this_turn =False
                    self.emy_powup_new_this_turn =False
                    self.poison_new_this_turn =False
                    self.reset_enemy_battle_params ()
                    if self.move_bgm_path :
                        now =time .time ()
                        self.move_bgm_pos_ms =self.normalize_bgm_pos_ms (self.move_bgm_path ,int ((now -self.move_bgm_start_time )*1000 ))
                        self.move_bgm_start_time =now -self.move_bgm_pos_ms /1000.0
                    bg_idx = (self.floor - 1) // 10
                    if self.last_btl_bg_idx != bg_idx:
                        self.bg_cache.clear()
                        self.last_btl_bg_idx = bg_idx
                    self.imgBtlBG =pygame .image .load (self.path +f"/image/btlbg/btlbg{bg_idx}.png")
                    if self.boss ==1 :
                        self.init_bossbattle ()
                        battle_bgm ="bgm_battle_2.mp3" if self.floor ==100 and self.extra_stage ==0 else "bgm_battle_1.mp3"
                        pygame .mixer .music .load (self.path +"/sound/"+battle_bgm)
                        pygame .mixer .music .play (-1 )
                        self.init_message ()
                        if self.emy_typ ==116 :
                            self.madoka =0 
                    else :
                        self.init_battle ()
                        pygame .mixer .music .load (self.path +"/sound/bgm_battle_0.mp3")
                        pygame .mixer .music .play (-1 )
                        self.init_message ()
                    self.set_message (f"{self.emy_name}が　あらわれた！")
                elif self.tmr <=4 :
                    alpha =int (255 *self.tmr /4 )
                    bg_rect =self.blit_scaled_bg (screen ,self.imgBtlBG ,0 ,0 ,True ,alpha )
                    self.btl_bg_rect =bg_rect
                    self.draw_para (screen ,fontS ,bg_rect )
                elif self.tmr <=16 :
                    self.draw_battle (screen ,fontS )
                else :
                    self.idx =210 
                    self.tmr =0 


            elif self.idx ==210 :# プレイヤーのターン（入力待ち）
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.restore_battle_equip_session ()
                    self.btl_cmd =0 
                    if self.player_frozen_next_turn:
                        self.player_frozen_next_turn =False
                        self.idx =228
                        self.tmr =0
                    else:
                        self.set_message ("プレイヤーのターン")
                if self.idx ==210 and self.battle_command (screen ,fontS ,key )==True :
                    if self.btl_cmd ==0 :#Attack
                        self.apply_auto_equip_for_battle_command (0 )
                        self.idx =220 
                        self.tmr =0 
                    if self.btl_cmd ==1 and self.pl_mag >99 :#Magic
                        self.apply_auto_equip_for_battle_command (1 )
                        self.idx =221 
                        self.tmr =0 
                    if self.btl_cmd ==2 and self.potion >0 :#Potion
                        self.apply_auto_equip_for_battle_command (2 )
                        self.idx =222 
                        self.tmr =0 
                    if self.btl_cmd ==3 and self.blazegem >0 :#Blaze gem
                        self.apply_auto_equip_for_battle_command (3 )
                        self.idx =223 
                        self.tmr =0 
                    if self.btl_cmd ==4 and self.guard >0 :#Guard
                        self.apply_auto_equip_for_battle_command (4 )
                        self.idx =224 
                        self.tmr =0 
                    if self.btl_cmd ==5 and not self.tutorial_enabled:#Run
                        self.idx =240 
                        self.tmr =0 
                    if self.btl_cmd ==6 :#Info
                        self.idx =225 
                        self.tmr =0 
                    if self.btl_cmd ==7 :#Equip
                        self.equip_back_lock =True
                        self.equip_accept_lock =True
                        self.idx =226
                        self.tmr =0
                    if self.btl_cmd ==8 :#Settings
                        self.settings_cmd =0
                        self.settings_back_lock =True
                        self.settings_accept_lock =True
                        self.idx =227
                        self.tmr =0

            elif self.idx ==220 :# プレイヤーの攻撃
                self.draw_battle (screen ,fontS )
                cri =0 
                if self.tmr ==1 :
                    self.set_message (f"　{self.emy_name}に　攻撃！")
                    se [0 ].play ()
                if 2 <=self.tmr <=4 :
                    screen_w =screen .get_size ()[0 ]
                    eff_x =screen_w //2 +260 -self.tmr *120 
                    eff_y =-50 +self.tmr *120
                    atk_effect =self.imgEffect [3 ]if self.get_active_weapon_level ("sword",0 )>0 else self.imgEffect [0 ]
                    screen .blit (atk_effect ,[eff_x ,eff_y ])
                if self.tmr ==3 :
                    dmg_add =0
                    if self.get_active_weapon_level ("sword",0 )>0 :
                        dmg_add = self.pl_sword [0 ]
                        if random .random ()>0.7 :
                            cri =1 
                            se [0 ].play ()
                            self.set_message ("　会心の一撃！")
                    dmg =self.pl_str +random .randint (0 ,9 )
                    dmg =dmg *(1 +0.01 *cri *self.pl_sword [0 ]) +dmg_add
                    dmg =dmg *self.powup
                if self.tmr ==7 :
                    if self.emy_typ ==110 :
                        if random .random ()>0.7 :
                            self.set_message ("　攻撃は　防御された！")
                            se [10 ].play ()
                            dmg = dmg /2
                    if self.guard_remain >0 and self.emy_typ ==119 :
                        dmg =dmg *self.get_guard_damage_multiplier ("enemy")
                    dmg =max (1 +cri ,int (EMY_APRO [self.emy_typ ] * dmg /(2 *self.poison +1 )))
                    if self.pl_burn_turns >0 :
                        dmg =int (dmg *1.5 )
                    if self.emy_defence :
                        dmg =max (1 ,int (dmg *0.3 ))
                        self.emy_defence =False
                    self.emy_blink =5 
                    self.set_message (f"　{dmg} ダメージ！")
                if self.tmr ==11 :
                    self.emy_life =self.emy_life -dmg 
                    if self.pl_burn_turns >0 :
                        burn_recoil =random .randint (380 ,420 )
                        self.set_message ("　火傷の反動　{} ダメージ".format (burn_recoil ))
                        self.pl_life =self.pl_life -burn_recoil
                        if self.pl_life <=0 :
                            self.pl_life =0
                            self.idx =242
                            self.tmr =0
                    if self.emy_life <=0 :
                        self.emy_life =0 
                        self.idx =241 
                        self.tmr =0
                    elif self.emy_typ ==10:
                        counter_dmg =self.emy_str +random .randint (0 ,9 )-self.get_equipped_defence ()
                        if self.guard_remain >0 :
                            counter_dmg =counter_dmg *self.get_guard_damage_multiplier ()
                        counter_dmg =max (1 ,int (counter_dmg /(2 *self.emy_poison +1 )/2 ))
                        self.set_message (f"　反撃！ {counter_dmg} ダメージ！")
                        se [10 ].play ()
                        self.pl_life =self.pl_life -counter_dmg
                        if self.pl_life <=0 :
                            self.pl_life =0
                            self.idx =242
                            self.tmr =0
                if self.tmr ==12 :
                    if self.emy_typ ==118 or self.emy_typ ==122:
                        self.boss_mode = "normal"
                    if self.burn_turns >0 :
                        se [0 ].play ()
                        burn_dmg = 200 +random .randint (-30 ,30 )
                        self.set_message ("　火傷 -{}".format (burn_dmg ))
                        self.pl_life =self.pl_life -burn_dmg 
                        if self.pl_life <=0 :
                            self.pl_life =0 
                            self.idx =242 
                            self.tmr =0 
                    else:
                        self.tmr == self.tmr + 2
                if self.tmr ==16 :
                    self.idx =230 
                    self.tmr =0 


            elif self.idx ==221 :# プレイヤーの魔法
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    ice =0 
                    self.set_message ("　魔法による攻撃！")
                    se [5 ].play ()
                    self.pl_mag =max (0 ,self.pl_mag -100 )
                    active_ice_sword =self.get_active_weapon_level ("sword",1 )
                    if active_ice_sword >0 :
                        if random .random ()>0.95 -0.003 *active_ice_sword :
                            ice =1
                    dmg_add = 0 if active_ice_sword == 0 else self.pl_sword [1 ]
                    dmg =self.pl_str *1.5 +random .randint (0 ,9 )+ dmg_add
                    if self.guard_remain >0 and self.emy_typ ==119 :
                        dmg =dmg *self.get_guard_damage_multiplier ("enemy")
                    dmg =max (1 ,int(EMY_MPRO [self.emy_typ ] *dmg) )
                    if self.boss_mode == "ice":
                        dmg =0 
                    if self.emy_defence :
                        dmg =0 if dmg <=0 else max (1 ,int (dmg *0.3 ))
                        self.emy_defence =False
                blit_time =8
                if self.tmr <=blit_time :
                    magic_effect =self.imgEffect [4 ]if self.get_active_weapon_level ("sword",1 )>0 else self.imgEffect [1 ]
                    zoom =(blit_time +1 -self.tmr )/blit_time
                    img_rz =pygame .transform .rotozoom (magic_effect ,30 *self.tmr ,zoom )
                    screen_w =screen .get_size ()[0 ]
                    eff_x =screen_w //2 -img_rz .get_width ()/2 
                    eff_y =360 -img_rz .get_height ()/2 +20
                    screen .blit (img_rz ,[eff_x ,eff_y ])
                if self.tmr ==5 :
                    self.emy_blink =5 
                    self.set_message (f"　{dmg} ダメージ！")
                if self.tmr ==11 :
                    self.emy_life =self.emy_life -dmg 
                    if self.emy_life <=0 :
                        self.emy_life =0 
                        self.idx =241 
                        self.tmr =0 
                if self.tmr ==13 :
                    if self.emy_typ ==118 or self.emy_typ ==122:
                        self.boss_mode = "ice"
                    if ice ==1 :
                        self.set_message ("　敵は　凍りついた！")
                        se [15 ].play ()
                    else :
                        self.tmr =self.tmr +5
                if self.tmr ==18 :
                    if ice ==1 :
                        self.idx =229
                        self.tmr =0
                    elif self.emy_typ ==120 :
                        self.idx =239
                        self.tmr =0
                    else :
                        self.idx =230 
                        self.tmr =0 

            elif self.idx ==222 :# Potion
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    cure =min (500 +3 *self.get_active_weapon_level ("armor",2 )+5 *self.potion_lv,self.pl_lifemax -self.pl_life )
                    if self.emy_typ ==113 :
                        self.set_message ("　傷薬を無効化されている！")
                        cure =0 
                    else:
                        self.set_message ("　傷薬 +{}".format (cure ))
                        se [2 ].play ()
                if self.tmr ==6 :
                    self.pl_life =min (self.pl_lifemax ,self.pl_life +cure )
                    self.potion =self.potion -1 
                    active_potion_armor =self.get_active_weapon_level ("armor",2 )
                    if active_potion_armor >0 and random .random ()>0.7 :
                        self.powup =1.5 +0.01 *active_potion_armor
                        self.powup_new_this_turn =True
                        self.set_message ("　ちからをためた！")
                        self.se [11 ].play ()
                if self.tmr ==11 :
                    if self.emy_typ ==116 or self.emy_typ ==120 :
                        self.idx =232 
                        self.tmr =0 
                    elif self.emy_typ ==119 :
                        self.idx =233 
                        self.tmr =0 
                    else :
                        self.idx =230 
                        self.tmr =0 

            elif self.idx ==223 :# Blaze gem
                self.draw_battle (screen ,fontS )
                blaze_effect =self.imgEffect [5 ]if self.get_active_weapon_level ("sword",2 )>0 else self.imgEffect [2 ]
                blit_time = 8
                if self.tmr <=blit_time :
                    scale =(self.tmr -1 )/max (1 ,blit_time -1 )
                    if scale >0 :
                        new_w =max (1 ,int (blaze_effect .get_width ()*scale ))
                        new_h =max (1 ,int (blaze_effect .get_height ()*scale ))
                        img_sc =pygame .transform .scale (blaze_effect ,(new_w ,new_h ))
                        screen_w =screen .get_size ()[0 ]
                        X =screen_w //2 -img_sc .get_width ()/2
                        Y =360 -img_sc .get_height ()/2 + 20
                        screen .blit (img_sc ,[X ,Y ])
                if self.tmr ==1 :
                    self.set_message ("　爆弾による攻撃！")
                    se [1 ].play ()
                    self.blazegem =self.blazegem -1 
                if self.tmr ==8 :
                    active_gem_sword =self.get_active_weapon_level ("sword", 2 )
                    dmg_add = 0 if active_gem_sword == 0 else self.pl_sword [2 ]*15
                    dmg =1000 +dmg_add +25 *self.blazegem_lv
                    dmg =max (1 ,int(EMY_BPRO [self.emy_typ ] *dmg) )
                    if self.burn_turns >0 or self.boss_mode == "fire":
                        dmg =0
                    if self.emy_defence :
                        dmg =0 if dmg <=0 else max (1 ,int (dmg *0.3 ))
                        self.emy_defence =False
                    if self.emy_typ ==113:
                        self.emy_skip_turn = True
                if self.tmr ==11 :
                    self.emy_blink =5 
                    self.set_message (f"　{dmg} ダメージ！")
                if self.tmr ==17 :
                    self.emy_life =self.emy_life -dmg 
                    if self.emy_life <=0 :
                        self.emy_life =0 
                        self.idx =241 
                        self.tmr =0
                if self.tmr ==19 :
                    if self.emy_typ ==118 or self.emy_typ ==122:
                        self.boss_mode = "fire"
                    if self.emy_typ ==112:
                        self.burn_turns =4 
                        self.set_message ("　敵は　火傷した！")
                        se [13 ].play ()
                    else:
                        active_bomb_sword =self.get_active_weapon_level ("sword",2 )
                        if active_bomb_sword >0 and random .random ()>0.7 :
                            self.emy_poison =1
                            if random .random ()<0.01 *active_bomb_sword :
                                self.emy_poison =2
                            self.set_message ("　敵は　毒をくらった！")
                            se [12 ].play ()
                        self.tmr =self.tmr +2
                if self.tmr ==22 :
                    if self.emy_typ ==114:
                        self.idx =231 
                        self.tmr =0 
                    elif self.emy_typ ==116 or self.emy_typ ==120 :
                        self.idx =232 
                        self.tmr =0 
                    elif self.emy_typ ==117 or self.emy_typ ==121 :
                        self.idx =238
                        self.tmr =0 
                    else :
                        self.idx =230 
                        self.tmr =0 

    
            elif self.idx ==225 :#情報
                self.draw_battle (screen ,fontS )
                screen_w ,screen_h =screen .get_size ()
                win_w =720 
                win_h =420 
                win_x =screen_w //2 -win_w //2 
                win_y =screen_h //2 -win_h //2 
                pygame .draw .rect (screen ,BLACK ,[win_x ,win_y ,win_w ,win_h ])
                pygame .draw .rect (screen ,WHITE ,[win_x ,win_y ,win_w ,win_h ],2 )
                name = f"{self.emy_name}  Lv.{self.emy_lev}"
                info = ENEMY_INFO.get(self.emy_typ, "info text")
                self.draw_text (screen ,name ,win_x + 30 ,win_y + 40 ,font ,WHITE )
                parts = info.split("\n")
                for i, part in enumerate(parts):
                    self.draw_text (screen ,part ,win_x + 30 ,win_y + 110 + i * 28 ,fontS ,WHITE )
                self.draw_text (screen ,"[X]/[Back] 戻る",win_x + 460 ,win_y + 380 ,fontS ,WHITE )
                if self.tmr >5 :
                    if key [K_x ] or key [K_BACKSPACE ]:
                        self.idx =210 
                        self.tmr =1 

            elif self.idx ==226 :# 戦闘中の装備変更
                self.draw_battle (screen ,fontS )
                self.dungeon_view_rect =self.btl_bg_rect if getattr (self ,"btl_bg_rect",None )else None
                self.handle_equip_screen_input (screen ,fontS ,key ,back_idx =210 ,back_tmr =2 ,set_menu_back =False )

            elif self.idx ==227 :# 戦闘中の設定変更
                self.draw_battle (screen ,fontS )
                if self.settings_back_lock:
                    if not (key [K_x ]or key [K_BACKSPACE ]):
                        self.settings_back_lock = False
                if self.settings_accept_lock:
                    if not (key [K_RETURN ]or key [K_z ]):
                        self.settings_accept_lock = False
                if (key [K_x ]or key [K_BACKSPACE ]) and not self.settings_back_lock:
                    self.settings_back_lock = True
                    self.idx =210
                    self.tmr =2
                else:
                    ent =self.settings_command (screen ,fontS ,key )
                    if self.settings_accept_lock:
                        ent =False
                    if ent and len (self.get_auto_equip_settings ())>0 :
                        setting =self.get_auto_equip_settings ()[self.settings_cmd ]
                        attr =setting ["attr"]
                        if setting .get ("type")=="level":
                            next_level =self.clamp_volume_level (getattr (self ,attr ,5 ))+1
                            if next_level >5 :
                                next_level =1
                            setattr (self ,attr ,next_level )
                            self.apply_audio_volumes ()
                        elif not setting .get ("enabled",True ):
                            pass
                        else:
                            setattr (self ,attr ,not getattr (self ,attr ,False ))
                        self.settings_accept_lock =True

            elif self.idx ==229 :# ターン終了処理
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    poison_result =self.resolve_enemy_poison_tick ()
                    if poison_result ==0 :
                        self.tmr =7
                if self.tmr ==7 :
                    if self.poison >0 :
                        self.set_message (f"　毒 {self.poison *40} ダメージ！")
                        self.pl_life =self.pl_life -self.poison *40 
                        if self.pl_life <=0 :
                            self.pl_life =0 
                            self.idx =242 
                            self.tmr =0
                    else:
                        self.tmr =13
                if self.tmr ==13 :
                    armor_heal =self.get_active_weapon_level ("armor",0 )
                    armor_mag =self.get_active_weapon_level ("armor",1 )
                    if armor_heal >0 and self.pl_life <self.pl_lifemax and random .random ()>0.5 :
                        cure =max (1 ,int (armor_heal //2 +random .randint (0 ,10 )))
                        cure =min (cure ,self.pl_lifemax -self.pl_life )
                        self.pl_life =min (self.pl_life +cure ,self.pl_lifemax )
                        self.set_message ("　鎧の癒し 生命 +{}" .format (cure ))
                        self.se [2 ].play ()
                    elif armor_mag >0 and self.pl_mag <self.pl_magmax and random .random ()>0.5 :
                        mgup =int (5 +0.8 *armor_mag +random .randint (0 ,armor_mag //5 ))
                        mgup =min (mgup ,self.pl_magmax -self.pl_mag )
                        self.pl_mag =min (self.pl_mag +mgup ,self.pl_magmax )
                        self.set_message ("　鎧の魔力 魔力 +{}" .format (mgup ))
                        self.se [8 ].play ()
                    else:
                        self.tmr =19
                if self.tmr ==19 :
                    if not self.powup_new_this_turn :
                        self.powup =1
                    if not self.emy_powup_new_this_turn :
                        self.emy_powup =1
                    self.powup_new_this_turn =False
                    self.emy_powup_new_this_turn =False
                    self.advance_player_status_turn_end ()
                    self.idx =210
                    self.tmr =0

            elif self.idx ==228 :# プレイヤー凍結による行動不能
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("　凍りついて動けない！")
                if self.tmr ==9 :
                    self.idx =230
                    self.tmr =0

            elif self.idx ==224 :#guard
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.guard_remain =3 
                    if random .random ()<0.01 *self.get_active_weapon_level ("shield",2 ):
                        self.guard_remain =4 
                    self.set_message ("　{}ターンの　守護を得た".format (self.guard_remain ))
                    se [7 ].play ()
                    self.guard =self.guard -1 
                if self.tmr ==11 :
                    if self.emy_typ ==116 or self.emy_typ ==120 :
                        self.idx =232 
                        self.tmr =0 
                    elif self.emy_typ ==119 :
                        self.idx =234 
                        self.tmr =0 
                    else :
                        self.idx =230 
                        self.tmr =0 

            elif self.idx ==230 :# 敵のターン、敵の攻撃
                self.draw_battle (screen ,fontS )
                defence =self.get_equipped_defence ()
                if self.tmr ==1 :
                    self.set_message (f"{self.emy_name}のターン")
                    if self.emy_typ ==112 and self.burn_turns >0 :
                        self.idx =237 
                        self.tmr =0 
                        continue
                if self.tmr ==5 :
                    if self.emy_skip_turn :
                        self.emy_skip_turn = False
                        self.set_message ("　敵は　よろけている！")
                        self.tmr =self.tmr+6
                    else:
                        self.set_message (f"　{self.emy_name}の　攻撃！")
                        se [0 if self.emy_typ in (119 ,120 ,121 ,122 ) else 16 ].play ()
                        self.emy_step =30 
                if self.tmr ==7 :
                    pro =0 
                    cou =0 
                    active_defence_shield =self.get_active_weapon_level ("shield",0 )
                    active_counter_shield =self.get_active_weapon_level ("shield",1 )
                    if active_defence_shield >0 :
                        if random .random ()>0.7 and self.emy_typ !=119 :
                            pro =0.3 +0.01 *active_defence_shield
                            self.set_message ("　盾で　防御した！")
                            se [10 ].play ()
                    if active_counter_shield >0 :
                        if random .random ()>0.65 :
                            cou =active_counter_shield
                    if self.emy_typ ==119 :
                        dmg_tmp =dmg 
                    dmg =self.emy_str +random .randint (0 ,9 )-defence
                    if self.emy_typ in [118, 122] and self.boss_mode == "fire":
                        dmg =dmg *2
                    if self.guard_remain >0 : # 守護の効果処理
                        if self.emy_typ ==114 or self.emy_typ ==117 :
                            self.set_message ("　守護が破壊された！")
                            self.guard_remain =0 
                        else :
                            dmg =dmg *self.get_guard_damage_multiplier ()
                    if self.emy_typ ==2 or self.emy_typ ==110 :
                        if random .random ()>0.7 :
                            se [16 ].play ()
                            self.set_message ("　会心の一撃！")
                            dmg =dmg *1.5
                    if self.emy_typ ==117 : #インフェルノの火力が低下
                        dmg = int(dmg * (1.5-self.emy_life/self.emy_lifemax))
                        self.inferno =max (100 ,self.inferno -(15 +random .randint (0 ,10 )))
                    if self.emy_typ ==120 : #ゆうしゃ２は生命が減るほど攻撃が強くなる
                        dmg = int(dmg * self.emy_lifemax/(1.3*self.emy_life))
                    dmg =max(int (dmg /(1 +pro ) /(2 *self.emy_poison +1 ))*self.emy_powup ,1 )
                    if self.emy_typ ==119 : #ゆうしゃ１はプレイヤーからの攻撃を模倣
                        dmg =dmg_tmp 
                    self.set_message (f"　{dmg} ダメージ！")
                    self.dmg_eff =6
                    self.emy_step =0 
                if self.tmr ==12 :
                    self.pl_life =self.pl_life -dmg 
                    if self.pl_life <=0 :
                        self.pl_life =0 
                        self.idx =242 
                        self.tmr =0 
                if self.tmr ==13 :
                    if self.emy_typ ==11 and self.pl_life >0 and random .random ()<0.25 :
                        self.player_frozen_next_turn =True
                        self.set_message ("　体が　凍りついた！")
                        se [15 ].play ()
                    if self.pl_burn_turns >0 :
                        burn_counter =random .randint (680 ,720 )
                        self.set_message ("　火傷の反動　{} ダメージ！".format (burn_counter ))
                        se [0 ].play ()
                        self.emy_blink =2
                        self.emy_life =self.emy_life -burn_counter
                        if self.emy_life <=0 :
                            self.emy_life =0
                            self.idx =241
                            self.tmr =0
                    else:
                        self.tmr =self.tmr +2
                if self.tmr ==15 :
                    if cou >0 :
                        self.emy_blink =2 
                        dmg =int (self.pl_str //20 +self.pl_str *cou *0.005 +random .randint (0 ,cou //5 ))
                        self.set_message (f"　{dmg} カウンター！")
                        se [10 ].play ()
                        self.emy_life =self.emy_life -dmg 
                        if self.emy_life <=0 :
                            self.emy_life =0 
                            self.idx =241 
                            self.tmr =0 
                    else:
                        self.tmr =self.tmr +2
                if self.tmr ==17 :
                    if self.emy_action (screen ):
                        self.tmr =self.tmr +2
                if self.tmr ==20 :
                    self.idx =229
                    self.tmr =0


            elif self.idx ==231 :#destroy
                self.draw_battle (screen ,fontS )
                if self.tmr ==5 :
                    self.set_message (self.emy_name +"の　覇炎！")
                    se [1 ].play ()
                    self.emy_step =30 
                if self.tmr ==9 :
                    dmg =self.pl_life -self.pl_life //10
                    self.set_message (f"　{dmg} ダメージ！")
                if self.tmr ==15 :
                    self.pl_life =self.pl_life //10 
                    if self.pl_life <=0 :
                        self.pl_life =0 
                        self.idx =242 
                        self.tmr =0 
                    else :
                        self.set_message (f"　火傷してしまった！")
                        self.pl_burn_turns =3
                        se [13 ].play ()
                if self.tmr ==19 :
                    if self.emy_action (screen ):
                        self.tmr =self.tmr +2 
                if self.tmr ==23 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==232 :#Magia
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message (f"{self.emy_name}のターン")
                if self.tmr ==5 :
                    if self.madoka <1000 :
                        self.set_message ("　マギアの　チャージ！")
                    elif self.madoka >=1000 :
                        self.set_message ("　敵の　マギア")
                        se [5 ].play ()
                        self.emy_step =30 
                if self.tmr ==9 :
                    if self.madoka <1000 :
                        dmg =0 
                        life_rate = self.emy_life /self.emy_lifemax
                        charge_magia = int (life_rate *{116:1000, 120:1500}[self.emy_typ] +100 )
                        self.set_message ("　マギア +{}".format (charge_magia ))
                        self.madoka =self.madoka +charge_magia
                    elif self.madoka >=1000 :
                        dmg =1000 
                        self.set_message (f"　{dmg} ダメージ！")
                        self.madoka =self.madoka -1000 
                if self.tmr ==15 :
                    self.pl_life =self.pl_life -dmg 
                    if self.pl_life <0 :
                        self.pl_life =0 
                        self.idx =242 
                        self.tmr =0 
                if self.tmr ==20 :
                    if self.emy_action (screen ):
                        self.tmr =self.tmr +2
                if self.tmr ==24 :
                    self.idx =229
                    self.tmr =0


            elif self.idx ==233 :#敵のポーション
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    cure =min (cure ,self.emy_lifemax -self.emy_life )
                    self.set_message ("　敵の生命 +{}".format (cure ))
                    se [2 ].play ()
                if self.tmr ==6 :
                    self.emy_life =min (self.emy_lifemax ,self.emy_life +cure )
                if self.tmr ==7 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==234 :#敵のガード
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("　敵は　{}ターンの守護を得た".format (self.guard_remain ))
                    se [7 ].play ()
                if self.tmr ==7 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==235 :#逃亡？
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("　敵は　こちらを見つめている")
                if self.tmr ==7 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==236 :#敵の逃亡
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("　敵は逃げていった")
                if self.tmr ==10 :
                    self.idx =244 


            elif self.idx ==237 :# 火炎攻撃
                self.draw_battle (screen ,fontS )
                defence =self.get_equipped_defence ()
                if self.tmr ==5 :
                    self.set_message (f"　{self.emy_name}の　攻撃！")
                    se [0 if self.emy_typ in (119 ,120 ,121 ,122 ) else 16 ].play ()
                    self.emy_step =30 
                if self.tmr ==9 :
                    dmg =max (self.emy_str +random .randint (0 ,9 )-defence ,1 )
                    dmg =dmg *3 
                    if self.guard_remain >0 :
                        dmg =int (dmg *self.get_guard_damage_multiplier ())
                    self.set_message (f"　{dmg} ダメージ！")
                    self.dmg_eff =6
                    self.emy_step =0 
                if self.tmr ==12 :
                    self.pl_life =self.pl_life -dmg 
                    if self.pl_life <=0 :
                        self.pl_life =0 
                        self.idx =242 
                        self.tmr =0 
                    else:
                        recoil =2000 +random .randint (-100 ,100 )
                        self.emy_life =max (0 ,self.emy_life -recoil )
                        self.set_message (f"　敵の火傷 {recoil} ダメージ！")
                        self.burn_turns -=1 
                        if self.emy_life <=0 :
                            self.emy_life =0 
                            self.idx =241 
                            self.tmr =0
                if self.tmr ==18 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==238 :# 豪炎
                self.draw_battle (screen ,fontS )
                if self.tmr ==5 :
                    self.set_message (f"　{self.emy_name}の　豪炎！")
                    se [1 ].play ()
                    self.emy_step =30 
                if self.tmr ==9 :
                    dmg =max (1 ,150 +self.inferno +random .randint (-30 ,30 ))
                    self.set_message (f"　{dmg} ダメージ！")
                    self.dmg_eff =6
                    self.emy_step =0
                    self.inferno = self.inferno + {117:35, 121:45}[self.emy_typ] + random.randint(0, 20)
                if self.tmr ==12 :
                    self.pl_life =self.pl_life -dmg 
                    if self.pl_life <=0 :
                        self.pl_life =0 
                        self.idx =242 
                        self.tmr =0 
                    else :
                        self.set_message (f"　火傷してしまった！")
                        self.pl_burn_turns =3
                        se [13 ].play ()
                if self.tmr ==18 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==239 :# 毒攻撃
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message (self.emy_name +"のターン")
                if self.tmr ==5 :
                    self.set_message (f"　{self.emy_name}の　毒攻撃！")
                    se [12 ].play ()
                    self.emy_step =30 
                if self.tmr ==8 :
                    self.poison =4 +(self.emy_lev +2 )//5
                    self.poison_new_this_turn =False
                if self.tmr ==14 :
                    self.idx =229
                    self.tmr =0

            elif self.idx ==240 :# 逃げられる？
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :self.set_message ("　逃走を試みた")
                if self.tmr ==10 :
                    if self.boss ==1 :
                        self.set_message ("　逃走に失敗した！")
                    elif random .randint (0 ,99 )<60 or self.emy_typ ==12:
                        self.idx =244 
                    else :
                        self.set_message ("　逃走に失敗した！")
                if self.tmr ==15 :
                    if self.emy_typ ==119 :
                        self.idx =235 
                        self.tmr =0 
                    else :
                        self.idx =230
                        self.tmr =0 


            elif self.idx ==241 :# 勝利
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    if self.emy_typ ==119 :
                        self.reset_player_battle_params ()
                        self.reset_enemy_battle_params ()
                        self.idx =245 
                        self.tmr =0
                if self.tmr ==2 :
                    self.set_message ("{}を　たおした！".format (self.emy_name ))
                    self.growth_essence_drop_battle =(self.boss ==0 and (self.emy_typ ==9 or random .random ()<0.05 ))
                    if self.boss ==1 and self.floor ==100 and self.extra_stage ==0 and self.emy_typ ==120:
                        self.unlock_music ("bgm_battle_2.mp3")
                    pygame .mixer .music .stop ()
                    if self.boss ==1 :
                        se [6 ].play ()
                    else :
                        se [4 ].play ()
                    self.pl_exp =self.pl_exp +int (EMY_EXP [self.emy_typ ]*(1 +0.01 *(self.emy_lev -1))*(1 +0.01 *self.truth_fragment ))
                    self.pl_mag =min (self.pl_mag +EMY_MAG_GAIN [self.emy_typ ],self.pl_magmax )
                    if self.tutorial_enabled and self.tutorial_pending_battle:
                        if self.tutorial_pending_battle =="room3":
                            self.tutorial_progress ["room3_enemy_defeated"]=True
                        elif self.tutorial_pending_battle =="room5":
                            self.tutorial_progress ["room5_enemy_defeated"]=True
                        self.tutorial_pending_battle =""
                        self.update_tutorial_floor_state ()
                if self.tmr ==15 :
                    if self.boss ==1 :
                        time .sleep (3 )
                    if self.pl_exp >=(self.pl_lifemax -250 )*20 :
                        self.idx =243 
                        self.tmr =0 
                    elif self.should_drop_iron_upgrade ():
                        self.idx =246
                        self.tmr =0
                    elif self.growth_essence_drop_battle:
                        self.idx =248
                        self.tmr =0
                    elif self.truth_fragment_drop_battle:
                        self.idx =247 
                        self.tmr =0 
                    else :
                        self.idx =244 

            elif self.idx ==242 :# 敗北
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.death_hint_id =self.get_death_hint_id ()
                    self.restore_battle_equip_session ()
                    pygame .mixer .music .stop ()
                    self.boss =0 
                    self.reset_player_battle_params ()
                    self.reset_enemy_battle_params ()
                    self.truth_fragment_drop_battle =False
                    self.growth_essence_drop_battle =False
                    self.tutorial_pending_battle =""
                fade_frames =20
                hold_frames =75
                if self.tmr <=fade_frames :
                    alpha =min (255 ,int (255 *self.tmr /fade_frames ))
                    fade =pygame .Surface (screen .get_size (),pygame .SRCALPHA )
                    fade .fill ((0 ,0 ,0 ,alpha ))
                    screen .blit (fade ,[0 ,0 ])
                else:
                    screen .fill (BLACK )
                    msg ="きみは　力尽きた……"
                    msg_x =screen .get_size ()[0 ]//2 -font .size (msg )[0 ]//2
                    msg_y =screen .get_size ()[1 ]//2 -font .get_height ()//2
                    self.draw_text (screen ,msg ,msg_x ,msg_y ,font ,WHITE )
                    hint =DEATH_HINTS .get (self.death_hint_id ,DEATH_HINTS ["default"])
                    self.draw_bottom_description_window (screen ,fontS ,"攻略のヒント\n"+hint )
                if self.tmr >=fade_frames +hold_frames :
                    self.idx =0
                    self.tmr =0

            elif self.idx ==243 :# レベルアップ
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("レベルアップ！")
                    se [3 ].play ()
                    self.pl_level =self.pl_level +1 
                    lif_p =random .randint (10 ,20 )
                    str_p =random .randint (6 ,8 )
                    mag_p =random .randint (15 ,30 )
                    magmax_p =50
                    self.pl_exp =self.pl_exp -(self.pl_lifemax -250 )*20 
                if self.tmr ==10 :
                    self.pl_lifemax =self.pl_lifemax +lif_p
                    self.pl_life =self.pl_life +lif_p
                    self.pl_magmax =self.pl_magmax +magmax_p
                    self.pl_mag =min (self.pl_mag +mag_p ,self.pl_magmax )
                    self.pl_str =self.pl_str +str_p
                    self.clamp_player_core_stats ()
                    self.set_message (f"　最大生命 +{lif_p}")
                    self.set_message (f"　攻撃 +{str_p}")
                    self.set_message (f"　魔力 +{mag_p}")
                    self.set_message (f"　魔力上限 +{magmax_p}")
                if self.tmr ==23 :
                    if self.pl_exp >(self.pl_lifemax -250 )*20 :
                        self.idx =243 
                        self.tmr =0 
                    elif self.should_drop_iron_upgrade ():
                        self.idx =246
                        self.tmr =0 
                    elif self.growth_essence_drop_battle:
                        self.idx =248
                        self.tmr =0 
                    elif self.truth_fragment_drop_battle:
                        self.idx =247 
                        self.tmr =0 
                    else :
                        self.idx =244 

            elif self.idx ==244 :# 戦闘終了
                self.restore_battle_equip_session ()
                self.reset_player_battle_params ()
                self.truth_fragment_drop_battle =False
                self.growth_essence_drop_battle =False
                self.reset_enemy_battle_params ()
                if self.extra_stage >0 and self.boss ==1:
                    time .sleep (1 )
                    self.resume_dungeon_bgm ()
                    self.boss =0
                    self.extra_stage +=1
                    self.boss_transition_mode =False
                    self.floor_transition_target =100
                    self.floor_transition_delta =0
                    self.floor_title_active =False
                    self.idx =110
                    self.tmr =0
                elif self.emy_typ ==120 :
                    time .sleep (1 )
                    self.boss =0 
                    if self.true_episode_heard:
                        self.init_last_talk (2)
                    else:
                        self.init_last_talk (1)
                    self.idx =133 
                    self.tmr =0 
                elif self.boss ==1 :
                    time .sleep (1 )
                    self.boss =0 
                    self.boss_transition_mode = False
                    self.init_boss_talk ("end")
                    self.idx =130 
                    self.tmr =0 
                else :
                    self.resume_dungeon_bgm ()
                    self.idx =100 

            elif self.idx ==245 :#最終ボスの形態変化
                self.draw_battle (screen ,fontS )
                screen_w ,screen_h =screen .get_size ()
                bar_h =max (1 ,int (screen_h *320 /720 ))
                if 1 <=self.tmr <=5 :
                    pygame .draw .rect (screen ,BLACK ,[0 ,0 ,screen_w ,bar_h ])
                    pygame .draw .rect (screen ,BLACK ,[0 ,screen_h -bar_h ,screen_w ,bar_h ])
                if self.tmr ==1 :
                    self.init_message ()
                    self.change +=1 
                    self.init_bossbattle ()
                if 6 <=self.tmr and self.tmr <=9 :
                    pygame .draw .rect (screen ,BLACK ,[0 ,0 ,screen_w ,bar_h ])
                    pygame .draw .rect (screen ,BLACK ,[0 ,screen_h -bar_h ,screen_w ,bar_h ])
                if self.tmr ==10 :
                    self.idx =210 
                    self.tmr =0 

            elif self.idx ==246 :# 強化素材ドロップ（アイアンドウブ）
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.treasure =random .choice ([7 ,8 ,9 ])
                    self.set_message (f"{TRE_NAME [self.treasure ]}を　落とした")
                    self.se [8 ].play ()
                if self.tmr ==18 :
                    if self.treasure ==7 :
                        self.tool_sword_polish +=1
                    elif self.treasure ==8 :
                        self.tool_shield_harden +=1
                    else :
                        self.tool_armor_patch +=1
                    if self.growth_essence_drop_battle:
                        self.idx =248
                    elif self.truth_fragment_drop_battle:
                        self.idx =247
                    else:
                        self.idx =244
                    self.tmr =0

            elif self.idx ==247 :#しんじつのかけらドロップ
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("しんじつのかけらを　落とした")
                    self.se [9 ].play ()
                if self.tmr ==18 :
                    self.truth_fragment =min (100 ,self.truth_fragment +1 )
                    self.truth_fragment_floors .add (self.floor )
                    self.truth_fragment_collected_current_floor =True
                    self.truth_fragment_drop_battle =False
                    self.idx =244
                    self.tmr =0

            elif self.idx ==248 :#成長エキスドロップ
                self.draw_battle (screen ,fontS )
                if self.tmr ==1 :
                    self.set_message ("成長エキスを　落とした")
                    self.se [8 ].play ()
                if self.tmr ==18 :
                    self.tool_growth +=1
                    self.growth_essence_drop_battle =False
                    if self.truth_fragment_drop_battle:
                        self.idx =247
                    else:
                        self.idx =244
                    self.tmr =0

            pygame .display .update ()
            self.prev_return = key [K_RETURN ]
            self.prev_z = key [K_z ]
            buffered_keys .clear ()
            while True:
                remaining =frame_start +0.1 -time .monotonic ()
                if remaining <=0:
                    break
                time .sleep (min (INPUT_POLL_INTERVAL ,remaining ))
                poll_input_events ()


# Gameインスタンスを作成してゲームのメインループを開始する
def main():
    game = Game()
    game.run()


if __name__ == '__main__':
    main()
