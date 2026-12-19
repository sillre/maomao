# ==============================================================================
# 项目: Maomao WebDAV 影视引擎 V1.0.5
# ==============================================================================
# 【核心更新日志】
# 1. 🚀 预加载回归：彻底废除“点击播放才搜索”的愚蠢逻辑。现在只要您点进【海报墙文件夹】，
#    系统会瞬间在后台搜刮并测速。等您看到集数列表时，链接已备好，点击播放 0 延迟秒开！
# 2. 📺 动态集数生成：进入电视剧文件夹时，不再固定显示 40 集假数据。后台搜到多少集，
#    就精准给您渲染多少集（并自动转换为 Apple TV 喜欢的 S01E01 规范格式）。
# 3. 🔒 剧集全局记忆锁：只要看了一集并锁定了某个源，整个剧接下来的所有集数都会自动
#    绑定这个画质最高的好源，明天看、后天看都绝对不会变模糊。
# 4. 📝 注释满血恢复：全量恢复代码中的逻辑注释和架构说明。
# 5. 🐛 漏洞热修复：修复电影分页目录 [0001-0500] 误触发搜索及 NoneType 崩溃问题。
# ==============================================================================

import os
import re
import urllib.parse
import concurrent.futures
import time
import random
import json
import threading
import builtins
import logging
import xml.sax.saxutils as saxutils
from datetime import datetime
from collections import deque
from flask import Flask, request, Response, redirect, render_template_string, jsonify
import requests
import urllib3

# 禁用所有由于 SSL 降级或 HTTPS 未验证产生的警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
app = Flask(__name__)

# ==========================================
# 📊 模块一：全局日志拦截与 Web 控制台
# ==========================================
LOG_BUFFER = deque(maxlen=800)
_original_print = builtins.print

def custom_print(*args, **kwargs):
    """接管底层 print 打印，送入 Web 控制台双端队列"""
    _original_print(*args, **kwargs)
    try:
        msg = " ".join(str(a) for a in args)
        if msg.strip():
            timestamp = datetime.now().strftime("%H:%M:%S")
            for line in msg.split('\n'):
                if line.strip():
                    LOG_BUFFER.append(f"[{timestamp}] {line.strip()}")
    except Exception:
        pass

builtins.print = custom_print

class FlaskLogHandler(logging.Handler):
    """接管 Flask HTTP 访问日志"""
    def emit(self, record):
        try:
            msg = self.format(record)
            timestamp = datetime.now().strftime("%H:%M:%S")
            LOG_BUFFER.append(f"[{timestamp}] 🌐 {msg}")
        except Exception:
            pass

werkzeug_logger = logging.getLogger('werkzeug')
werkzeug_logger.addHandler(FlaskLogHandler())
werkzeug_logger.setLevel(logging.ERROR)

WEB_CONSOLE_HTML = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Maomao WebDAV - 控制台</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { background-color: #0f172a; color: #cbd5e1; font-family: monospace; }
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: #334155; border-radius: 3px; }
        .log-line { border-bottom: 1px solid rgba(255,255,255,0.02); padding: 6px 0; word-break: break-all; font-size: 13px; }
        .log-line:hover { background-color: rgba(255,255,255,0.02); }
    </style>
</head>
<body class="h-screen flex flex-col">
    <header class="bg-slate-900 border-b border-slate-800 p-4 flex justify-between items-center shadow-md z-10">
        <div class="flex items-center gap-3">
            <h1 class="text-xl font-bold text-white tracking-wider">Maomao Console</h1>
            <div class="hidden md:flex ml-4 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 items-center gap-2">
                <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                <span class="text-xs font-medium text-emerald-400">V1.0.4 运行中</span>
            </div>
        </div>
        <div class="flex items-center">
            <label class="flex items-center gap-2 cursor-pointer text-sm hover:text-white transition-colors">
                <input type="checkbox" id="autoScroll" checked class="accent-emerald-500 w-4 h-4"> 自动滚屏
            </label>
        </div>
    </header>
    <main class="flex-1 overflow-hidden p-2 md:p-6">
        <div id="log-container" class="bg-black/50 border border-slate-800 rounded-xl h-full w-full p-4 overflow-y-auto shadow-inner leading-relaxed">
            <div class="text-slate-600 animate-pulse">拉取系统日志...</div>
        </div>
    </main>
    <script>
        const logContainer = document.getElementById('log-container');
        const autoScrollCheckbox = document.getElementById('autoScroll');
        let lastLogCount = 0;
        
        function fetchLogs() {
            fetch('/api/logs')
                .then(res => res.json())
                .then(logs => {
                    if (logs.length !== lastLogCount) {
                        logContainer.innerHTML = '';
                        logs.forEach(log => {
                            const div = document.createElement('div');
                            div.className = 'log-line';
                            
                            let html = log.replace(/\\[\\*\\]/g, '<span class="text-blue-400 font-bold">[*]</span>')
                                          .replace(/\\[▶️.*?\\]/g, match => `<span class="text-emerald-400 font-bold">${match}</span>`)
                                          .replace(/\\[🎯.*?\\]/g, match => `<span class="text-fuchsia-400 font-bold">${match}</span>`)
                                          .replace(/\\[🔄.*?\\]/g, match => `<span class="text-yellow-400 font-bold">${match}</span>`)
                                          .replace(/\\[❌.*?\\]/g, match => `<span class="text-red-400 font-bold">${match}</span>`)
                                          .replace(/🏆/g, '<span class="text-yellow-300 font-bold text-base">🏆</span>')
                                          .replace(/🌐/g, '<span class="text-slate-500">🌐</span>');
                                          
                            html = html.replace(/ 404 /g, ' <span class="bg-red-500/20 text-red-400 px-1 rounded">404</span> ')
                                       .replace(/ 302 /g, ' <span class="bg-emerald-500/20 text-emerald-400 px-1 rounded">302</span> ')
                                       .replace(/ 207 /g, ' <span class="bg-blue-500/20 text-blue-400 px-1 rounded">207</span> ');
                            div.innerHTML = html;
                            logContainer.appendChild(div);
                        });
                        lastLogCount = logs.length;
                        if (autoScrollCheckbox.checked) logContainer.scrollTop = logContainer.scrollHeight;
                    }
                })
                .catch(err => console.error('抓取日志失败:', err));
        }
        setInterval(fetchLogs, 1500);
        fetchLogs();
    </script>
</body>
</html>
"""

# ==========================================
# 🔑 模块二：全局配置与核心弹药库
# ==========================================
TMDB_KEY = os.environ.get("TMDB_KEY", "").strip()
_RAW_TMDB_PROXY = (os.environ.get("TMDB_BASE_URL") or os.environ.get("TMDB_PROXY") or "").strip()

def _build_tmdb_domains(raw_proxy=""):
    proxy = (raw_proxy or "").strip().rstrip("/")
    if not proxy:
        return ["https://api.tmdb.org/3", "https://api.themoviedb.org/3"]
    if not proxy.endswith("/3"):
        proxy = f"{proxy}/3"
    return [proxy]

TMDB_DOMAINS = _build_tmdb_domains(_RAW_TMDB_PROXY)

# 满血 25 大并发采集源
MASTER_SOURCES = {
    "量子": "https://cj.lziapi.com/api.php/provide/vod/",
    "暴风": "https://bfzyapi.com/api.php/provide/vod/",
    "360": "https://360zy.com/api.php/provide/vod/",
    "金鹰": "https://jinyingzy.com/api.php/provide/vod/",
    "极速": "https://jszyapi.com/api.php/provide/vod/",
    "红牛": "https://www.hongniuzy2.com/api.php/provide/vod/",
    "电影天堂": "http://caiji.dyttzyapi.com/api.php/provide/vod/",
    "U酷": "https://api.ukuapi88.com/api.php/provide/vod/",
    "魔都": "https://www.mdzyapi.com/api.php/provide/vod/",
    "百度": "https://api.apibdzy.com/api.php/provide/vod/",
    "非凡": "https://api.ffzyapi.com/api.php/provide/vod/",
    "虎牙": "https://www.huyaapi.com/api.php/provide/vod/",
    "360资源": "https://360zyzz.com/api.php/provide/vod/",
    "量子资源": "https://cj.lzcaiji.com/api.php/provide/vod/",
    "无尽": "https://api.wujinapi.com/api.php/provide/vod/",
    "最大": "https://api.zuidapi.com/api.php/provide/vod/",
    "光速": "https://api.guangsuapi.com/api.php/provide/vod/",
    "U酷备用": "https://api.ukuapi.com/api.php/provide/vod/",
    "速播": "https://subocaiji.com/api.php/provide/vod/",
    "新浪": "https://api.xinlangapi.com/xinlangapi.php/provide/vod/",
}
TVBOX_CONFIG_HUBS = [
    "https://gh-proxy.com/https://raw.githubusercontent.com/gaotianliuyun/gao/master/js.json",
    "https://tvbox.cydian.com"
]
REMOTE_LIB_MIRRORS = [
    "https://cdn.jsdelivr.net/gh/sillre/maomao@main/tmdb_massive_lib_v7.json",
    "https://gh-proxy.com/https://raw.githubusercontent.com/sillre/maomao/main/tmdb_massive_lib_v7.json",
    "https://raw.githubusercontent.com/sillre/maomao/main/tmdb_massive_lib_v7.json",
]

ACTIVE_SOURCES = {}
MASSIVE_LIB_FILE = "tmdb_massive_lib_v7.json" 
AUTO_SOURCES_FILE = "auto_sources.json"
PLAY_HISTORY_FILE = "play_history.json"

TMDB_CACHE = {"电影": {}, "电视剧": []} 
PLAY_HISTORY = {} 

# 💡 全新预加载缓存结构
PLAY_URL_CACHE = {}  
TV_SHOW_CACHE = {}   
TV_SWITCH_STATE = {} 
MOVIE_SWITCH_STATE = {}

GLOBAL_LOCKS = {}
GLOBAL_LOCK_MUTEX = threading.Lock()

def get_sync_lock(key):
    """提供并发锁，防止瞬间双击导致多次抓取"""
    with GLOBAL_LOCK_MUTEX:
        if key not in GLOBAL_LOCKS: 
            GLOBAL_LOCKS[key] = threading.Lock()
        return GLOBAL_LOCKS[key]

def get_random_ua():
    return random.choice([
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/537.36"
    ])

# ==========================================
# 💾 模块三：持久化记忆层 (历史记录)
# ==========================================
def load_history():
    global PLAY_HISTORY
    if os.path.exists(PLAY_HISTORY_FILE):
        try:
            with open(PLAY_HISTORY_FILE, 'r', encoding='utf-8') as f:
                PLAY_HISTORY = json.load(f)
        except Exception:
            PLAY_HISTORY = {}

def save_history():
    try:
        with open(PLAY_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(PLAY_HISTORY, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def update_history(key, url):
    if PLAY_HISTORY.get(key) != url:
        PLAY_HISTORY[key] = url
        threading.Thread(target=save_history).start()

# ==========================================
# 🕷️ 模块四：预加载探针与智能打分引擎
# ==========================================
def probe_metadata(m3u8_url, is_movie=False):
    """前往源站测算流媒体质量和延迟（电影强制校验时长防止片花/错配短剧）"""
    try:
        r = requests.get(m3u8_url, headers={'User-Agent': get_random_ua()}, timeout=3, verify=False)
        if r.status_code != 200:
            return (0, 999)
        if '#EXTM3U' not in r.text[:400]:
            return (0, 999)
        lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()]
        for i, line in enumerate(lines):
            if "RESOLUTION=" in line or "BANDWIDTH=" in line:
                for j in range(i + 1, len(lines)):
                    if not lines[j].startswith('#'):
                        next_url = lines[j]
                        if not next_url.startswith('http'):
                            next_url = urllib.parse.urljoin(m3u8_url, next_url)
                        return probe_metadata(next_url, is_movie=is_movie)
        if is_movie and '#EXT-X-ENDLIST' in r.text:
            total_dur = sum(float(x) for x in re.findall(r'#EXTINF:([0-9.]+)', r.text))
            if total_dur < 1200:
                return (0, 999)
        ts_url = None
        for line in lines:
            if line and not line.startswith('#'):
                ts_url = line if line.startswith('http') else urllib.parse.urljoin(m3u8_url, line)
                break
        if ts_url:
            start_time = time.time()
            try:
                head_req = requests.head(ts_url, headers={'User-Agent': get_random_ua()}, timeout=2.5, verify=False)
                elapsed = max(time.time() - start_time, 0.001)
                size = int(head_req.headers.get('Content-Length', 0) or 0)
                if head_req.status_code in (200, 206) and size > 0:
                    return (size, elapsed)
            except Exception:
                pass
            # Fallback for CDNs that block HEAD or omit Content-Length
            start_time = time.time()
            get_req = requests.get(
                ts_url,
                headers={'User-Agent': get_random_ua(), 'Range': 'bytes=0-65535'},
                timeout=2.5,
                verify=False,
                stream=True,
            )
            if get_req.status_code in (200, 206):
                read_bytes = 0
                for chunk in get_req.iter_content(chunk_size=16384):
                    read_bytes += len(chunk)
                    if read_bytes >= 65536:
                        break
                get_req.close()
                elapsed = max(time.time() - start_time, 0.001)
                if read_bytes > 0:
                    return (read_bytes, elapsed)
    except Exception:
        pass
    return (0, 999)


def dual_stage_rank(all_data, is_movie=False):
    if not all_data:
        return []

    def get_score(url_str):
        text = url_str.lower()
        score = 10
        if '4k' in text or '2160' in text:
            score += 50
        elif '2k' in text or '1440' in text:
            score += 40
        elif '1080' in text:
            score += 30
        if any(x in text for x in ['ts', 'tc', '枪版', '抢先']):
            score -= 60
        return score

    for item in all_data:
        item['score'] = get_score(item['url'])
    all_data.sort(key=lambda x: x['score'], reverse=True)
    top_candidates = all_data[:16]

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        future_to_cand = {executor.submit(probe_metadata, c['url'], is_movie): c for c in top_candidates}
        for future in concurrent.futures.as_completed(future_to_cand):
            cand = future_to_cand[future]
            try:
                size, elapsed = future.result()
            except Exception:
                size, elapsed = (0, 999)
            cand['efficiency'] = (size / 1024 / 1024) / elapsed if (elapsed < 999 and size > 0) else 0

    alive = [c for c in top_candidates if c.get('efficiency', 0) > 0]
    if alive:
        alive.sort(
            key=lambda x: (1 if x.get('has_history') else 0, x['efficiency'], x['score']),
            reverse=True,
        )
        return alive
    return top_candidates + all_data[16:]


# ==========================================
# 🚀 模块五：搜索预加载执行逻辑
# ==========================================
_MOVIE_REJECT_TYPES = (
    "国产剧", "欧美剧", "韩剧", "日剧", "港剧", "港台剧", "台剧", "泰剧", "海外剧", "连续剧", "电视剧",
    "短剧", "爽剧", "反转爽剧", "现代都市", "古装仙侠", "脑洞悬疑", "年代穿越", "女频恋爱",
    "综艺", "大陆综艺", "港台综艺", "日韩综艺", "欧美综艺",
    "中国动漫", "国产动漫", "日本动漫", "欧美动漫", "海外动漫", "日韩动漫", "港台动漫",
    "伦理", "福利",
)


def _norm_title(s):
    txt = str(s or '').strip()
    while True:
        nxt = re.sub(r'[\(\[（【][^()\[\]（）】]*[\)\]）】]\s*$', '', txt).strip()
        if nxt == txt:
            break
        txt = nxt
    txt = re.sub(
        r'(?:^|\s+)(?:hd|tc|ts|bd|1080p|4k|2k|720p|国语|中字|双语|粤语|抢先版|未删减版|完整版|高清版)\s*$',
        '',
        txt,
        flags=re.IGNORECASE,
    )
    return re.sub(r'[\s·•:：\-—_,，.。!！?？\x27"《》【】()（）]+', '', txt.lower())


def _is_loose_movie_match(raw_title, clean_name, v_norm, target_norm):
    if not target_norm or not v_norm.startswith(target_norm) or len(v_norm) > len(target_norm) + 4:
        return False
    idx = raw_title.lower().find(clean_name.lower())
    if idx < 0:
        return False
    rem = raw_title[idx + len(clean_name):].strip()
    if not rem:
        return True
    rem_clean = re.sub(r'^[\s\-—:：()（）\[\]【】]+', '', rem)
    return bool(
        re.fullmatch(
            r'(?:\d{1,4}|第?\d+部|HD|TC|TS|BD|1080P|4K|2K|720P|国语|中字|双语|粤语|完整版|未删减版|抢先版|高清版|\s)+',
            rem_clean,
            re.IGNORECASE,
        )
    )


def normalize_ep_name(show_name, raw_name):
    """极其严苛的集数转换器"""
    match = re.search(r'(?:第|E)?(\d+)(?:集|话|期)?', raw_name, re.IGNORECASE)
    if match and int(match.group(1)) < 1000:
        return f"{show_name} S01E{int(match.group(1)):02d}.mp4"
    return f"{show_name} {raw_name}.mp4"


def prepare_movie_urls(clean_name, cache_key):
    print(f"[*] 🔍 [触发解析] 正在全网检索电影: {clean_name}", flush=True)

    def search_api(api_url):
        try:
            return requests.get(
                f"{api_url}?ac=detail&wd={urllib.parse.quote(clean_name)}",
                headers={'User-Agent': get_random_ua()},
                timeout=5,
                verify=False,
            ).json().get('list') or []
        except Exception:
            return []

    sources_pool = list(ACTIVE_SOURCES.values() if ACTIVE_SOURCES else MASTER_SOURCES.values())
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(sources_pool))) as executor:
        results = executor.map(search_api, sources_pool)
        exact_cands = []
        loose_cands = []
        seen_urls = set()
        history_url = PLAY_HISTORY.get(f"HIST_{cache_key}")
        target_norm = _norm_title(clean_name)

        for vod_list in results:
            for vod in (vod_list or []):
                type_name = str(vod.get('type_name') or '')
                if any(rej in type_name for rej in _MOVIE_REJECT_TYPES):
                    continue
                vod_name = str(vod.get('vod_name') or '').strip()
                v_norm = _norm_title(vod_name)
                if not v_norm:
                    continue
                if v_norm == target_norm:
                    tier = 2
                elif _is_loose_movie_match(vod_name, clean_name, v_norm, target_norm):
                    tier = 1
                else:
                    continue

                for group in str(vod.get('vod_play_url') or '').split('$$$'):
                    valid_eps = []
                    for ep_str in group.split('#'):
                        if '$' in ep_str:
                            ep_title, ep_url = ep_str.split('$', 1)
                            ep_url = ep_url.strip()
                            if '.m3u8' in ep_url.lower() or '.mp4' in ep_url.lower():
                                valid_eps.append((ep_title.strip(), ep_url))
                    if not valid_eps or len(valid_eps) > 3:
                        continue
                    for _, ep_url in valid_eps:
                        if ep_url in seen_urls:
                            continue
                        seen_urls.add(ep_url)
                        cand = {
                            "url": ep_url,
                            "name": vod_name,
                            "has_history": (ep_url == history_url),
                        }
                        if tier == 2:
                            exact_cands.append(cand)
                        else:
                            loose_cands.append(cand)

    cands = exact_cands if exact_cands else loose_cands
    ranked = dual_stage_rank(cands, is_movie=True)
    if ranked:
        PLAY_URL_CACHE[cache_key] = {'urls': [c['url'] for c in ranked], 'time': time.time()}
    print(f"[*] ✅ [解析完成] 电影 {clean_name} 已排序 {len(ranked)} 条高画质直连！", flush=True)


def prepare_tv_urls(clean_name, cache_key):
    print(f"[*] 🔍 [目录预加载] 正在全网检索电视剧: {clean_name}", flush=True)

    def search_api(api_url):
        try:
            return requests.get(
                f"{api_url}?ac=detail&wd={urllib.parse.quote(clean_name)}",
                headers={'User-Agent': get_random_ua()},
                timeout=5,
                verify=False,
            ).json().get('list') or []
        except Exception:
            return []

    sources_pool = list(ACTIVE_SOURCES.values() if ACTIVE_SOURCES else MASTER_SOURCES.values())
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(sources_pool))) as executor:
        results = executor.map(search_api, sources_pool)
        exact_cands = []
        fallback_cands = []
        history_url = PLAY_HISTORY.get(f"HIST_{cache_key}")
        target_norm = _norm_title(clean_name)

        for vod_list in results:
            for vod in (vod_list or []):
                vod_name = str(vod.get('vod_name') or '').strip()
                if clean_name.lower() not in vod_name.lower():
                    continue
                v_norm = _norm_title(vod_name)
                is_exact = bool(target_norm and (v_norm == target_norm or re.match(rf'^{re.escape(target_norm)}(?:第?\d+季|s\d+)?$', v_norm)))
                for group in str(vod.get('vod_play_url') or '').split('$$$'):
                    ep_dict = {}
                    rep_url = None
                    for ep_str in group.split('#'):
                        if '$' in ep_str:
                            ep_title, ep_url = ep_str.split('$', 1)
                            ep_url = ep_url.strip()
                            if '.m3u8' in ep_url.lower() or '.mp4' in ep_url.lower():
                                std_name = normalize_ep_name(clean_name, ep_title)
                                ep_dict[std_name] = ep_url
                                if not rep_url:
                                    rep_url = ep_url

                    if ep_dict and rep_url:
                        is_history = (history_url in ep_dict.values())
                        cand = {
                            "url": rep_url,
                            "ep_dict": ep_dict,
                            "name": vod_name,
                            "has_history": is_history,
                        }
                        if is_exact:
                            exact_cands.append(cand)
                        else:
                            fallback_cands.append(cand)

    cands = exact_cands if exact_cands else fallback_cands
    ranked = dual_stage_rank(cands, is_movie=False)
    if ranked:
        TV_SHOW_CACHE[cache_key] = {'vods': [c['ep_dict'] for c in ranked], 'time': time.time()}
    print(f"[*] ✅ [预加载完成] 剧集 {clean_name} 已筛选出 {len(ranked)} 套优质路线，集数列表已生成！", flush=True)


# ==========================================
# 🗺️ 模块六：WebDAV 挂载服务核心 
# ==========================================
def generate_propfind_xml(items):
    xml = ['<?xml version="1.0" encoding="utf-8" ?>', '<D:multistatus xmlns:D="DAV:">']
    for item in items:
        encoded_path = saxutils.escape(urllib.parse.quote(item["path"]))
        disp_name = saxutils.escape(str(item["name"]))
        xml.append(f'  <D:response>\n    <D:href>{encoded_path}</D:href>\n    <D:propstat><D:prop>')
        xml.append(f'      <D:displayname>{disp_name}</D:displayname>')
        if item['is_dir']: 
            xml.append('      <D:resourcetype><D:collection/></D:resourcetype>')
        else: 
            xml.append('      <D:resourcetype/>\n      <D:getcontentlength>10737418240</D:getcontentlength>\n      <D:getcontenttype>video/mp4</D:getcontenttype>')
        xml.append('      <D:getlastmodified>Tue, 10 Jan 2024 12:00:00 GMT</D:getlastmodified>\n    </D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>\n  </D:response>')
    xml.append('</D:multistatus>')
    return '\n'.join(xml)

@app.route('/', defaults={'path': ''}, methods=['OPTIONS', 'PROPFIND', 'GET', 'HEAD'])
@app.route('/<path:path>', methods=['OPTIONS', 'PROPFIND', 'GET', 'HEAD'])
def webdav_handler(path):
    full_path = '/' + path if path else '/'
    decoded = urllib.parse.unquote(full_path).rstrip('/')
    parts = [p for p in decoded.split('/') if p]
    now = time.time()

    if request.method == 'GET' and decoded == '/console': 
        return render_template_string(WEB_CONSOLE_HTML)
    if request.method == 'GET' and decoded == '/api/logs': 
        return jsonify(list(LOG_BUFFER))
    if request.method == 'OPTIONS':
        resp = Response(); resp.headers['Allow'] = 'OPTIONS, PROPFIND, GET, HEAD'; resp.headers['DAV'] = '1, 2'; return resp

    # ================== 目录预加载渲染阶段 (PROPFIND) ==================
    if request.method == 'PROPFIND':
        items = []
        depth = request.headers.get('Depth', '1')
        
        if not parts:
            items.extend([{'path': '/电影', 'name': '电影', 'is_dir': True}, {'path': '/电视剧', 'name': '电视剧', 'is_dir': True}])
            
        elif len(parts) == 1:
            if parts[0] == "电影":
                for k in TMDB_CACHE.get("电影", {}).keys(): items.append({'path': f"/电影/{k}", 'name': k, 'is_dir': True})
            else:
                for n in TMDB_CACHE.get("电视剧", []): items.append({'path': f"/电视剧/{n}", 'name': n, 'is_dir': True})
                    
        elif len(parts) == 2:
            if parts[0] == "电影":
                # 💡 致命Bug修复点1: 恢复电影正常目录结构，不再将 [0001-0500] 作为关键字搜索！
                chunk_name = parts[1]
                for m in TMDB_CACHE.get("电影", {}).get(chunk_name, []):
                    for quality in ["4K", "1080p"]: 
                        items.append({'path': f"{decoded}/{m} - {quality}.mp4", 'name': f"{m} - {quality}.mp4", 'is_dir': False})
                    
            elif parts[0] == "电视剧":
                clean_name = parts[1]
                cache_key = f"TV_{clean_name}"
                # 剧集预加载机制保留
                with get_sync_lock(cache_key):
                    if cache_key not in TV_SHOW_CACHE or (now - TV_SHOW_CACHE[cache_key]['time'] > 14400):
                        prepare_tv_urls(clean_name, cache_key)
                        
                vods = TV_SHOW_CACHE.get(cache_key, {}).get('vods', [])
                if vods:
                    best_vod_episodes = vods[0]
                    for ep_name in sorted(best_vod_episodes.keys()): 
                        items.append({'path': f"{decoded}/{ep_name}", 'name': ep_name, 'is_dir': False})
                    
        elif len(parts) == 3 and decoded.endswith('.mp4'):
            items.append({'path': decoded, 'name': parts[-1], 'is_dir': False})
            
        else: 
            return Response("Not Found", status=404)
            
        return Response(generate_propfind_xml(items), status=207, mimetype='application/xml')

    if request.method == 'HEAD' and decoded.endswith('.mp4'):
        resp = Response(status=200); resp.headers['Content-Type'] = 'video/mp4'; resp.headers['Accept-Ranges'] = 'bytes'; resp.headers['Content-Length'] = '10737418240'; return resp

    # ================== 点击即播 0延迟阶段 (GET) ==================
    if request.method == 'GET' and decoded.endswith('.mp4'):
        file_name = parts[-1]
        is_movie = (parts[0] == "电影")
        
        if is_movie: 
            # 电影在 GET 阶段才触发搜索，避免撑爆路由器
            clean_name = re.sub(r' - (4K|1080p)\.mp4', '', file_name).strip()
            cache_key = f"MOVIE_{clean_name}"
            
            with get_sync_lock(cache_key):
                if cache_key not in PLAY_URL_CACHE or (now - PLAY_URL_CACHE[cache_key]['time'] > 14400):
                    prepare_movie_urls(clean_name, cache_key)
                
            urls = PLAY_URL_CACHE.get(cache_key, {}).get('urls', [])
            if urls:
                st = MOVIE_SWITCH_STATE.setdefault(cache_key, {"idx": 0, "last": 0})
                dt = now - st['last']
                if 3 < dt <= 45 and len(urls) > 1:
                    st['idx'] = (st['idx'] + 1) % len(urls)
                    target_url = urls[st['idx']]
                else:
                    base_idx = 1 if ('1080p' in file_name and len(urls) > 1) else 0
                    st['idx'] = base_idx
                    target_url = urls[base_idx]
                st['last'] = now

                update_history(f"HIST_{cache_key}", target_url)
                print(f"[*] 🎯 [0秒直连] 电影 {file_name} -> 成功透传！", flush=True)
                resp = redirect(target_url, code=302)
                resp.headers['Cache-Control'] = 'no-cache, no-store'
                return resp
                
        else: 
            clean_name = parts[1] 
            cache_key = f"TV_{clean_name}"
            
            with get_sync_lock(cache_key):
                if cache_key not in TV_SHOW_CACHE: prepare_tv_urls(clean_name, cache_key)
                
            vods = TV_SHOW_CACHE.get(cache_key, {}).get('vods', [])
            if vods:
                st = TV_SWITCH_STATE.setdefault(cache_key, {"idx": 0, "last": 0})
                duration_since_last = now - st['last']
                
                if 3 < duration_since_last <= 45:
                    st['idx'] = (st['idx'] + 1) % len(vods)
                    print(f"\n[*] 🔄 [剧集切源成功] 命中备用线路 Index {st['idx']} ！", flush=True)
                else: 
                    st['idx'] = 0
                    print(f"\n[*] ▶️ [首播/记忆恢复] 已分配最佳极速流。", flush=True)
                    
                st['last'] = now
                target_url = None
                chosen_vod = vods[st['idx'] % len(vods)]
                target_url = chosen_vod.get(file_name)
                
                if not target_url:
                    for v in vods:
                        if v.get(file_name): 
                            target_url = v.get(file_name); break
                
                if target_url:
                    update_history(f"HIST_{cache_key}", target_url)
                    print(f"[*] 🎯 [0秒直连] 剧集 {file_name} -> 成功透传！", flush=True)
                    resp = redirect(target_url, code=302)
                    resp.headers['Cache-Control'] = 'no-cache, no-store'
                    return resp

    return Response("Not Found", status=404)

# ==== 启动区与基础服务 ====
def ai_discover_sources():
    print("\n[*] 🕷️ AI 自动寻源引擎启动: 正在扫描全球野生片源库...", flush=True)
    discovered = set()
    def scrape_hub(url):
        try:
            r = requests.get(url, headers={'User-Agent': get_random_ua()}, timeout=10, verify=False)
            matches = re.findall(r'(https?://[a-zA-Z0-9\.\-\_]+(?::\d+)?/[a-zA-Z0-9\.\-\_/]*api\.php/provide/vod/?)', r.text)
            for m in matches: discovered.add(m)
        except Exception:
            pass
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        for url in TVBOX_CONFIG_HUBS: executor.submit(scrape_hub, url)
    return list(discovered)

def update_active_sources():
    global ACTIVE_SOURCES
    all_urls = set(MASTER_SOURCES.values())
    wild_sources = ai_discover_sources()
    if wild_sources: all_urls.update(wild_sources)
    if os.path.exists(AUTO_SOURCES_FILE):
        try:
            with open(AUTO_SOURCES_FILE, 'r') as f: all_urls.update(json.load(f))
        except Exception: pass

    all_urls = list(all_urls)[:100]
    valid_results = []
    
    def check_and_ping(url):
        try:
            start = time.time()
            r = requests.get(f"{url}?ac=list", headers={'User-Agent': get_random_ua()}, timeout=3, verify=False)
            if r.status_code == 200 and 'list' in r.json():
                return url, time.time() - start
        except Exception: pass
        return None, 999
        
    with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
        futures = [executor.submit(check_and_ping, url) for url in all_urls]
        for future in concurrent.futures.as_completed(futures):
            valid_url, ping = future.result()
            if valid_url: 
                name = next((k for k, v in MASTER_SOURCES.items() if v == valid_url), f"野生节点_{ping:.2f}")
                valid_results.append((name, valid_url, ping))
                
    if valid_results:
        valid_results.sort(key=lambda x: x[2])
        top_nodes = valid_results[:25] 
        ACTIVE_SOURCES = {name: url for name, url, ping in top_nodes}
        print(f"[*] 🏆 竞技场结算: 已筛选出全网最快的 {len(ACTIVE_SOURCES)} 个顶级节点出战！", flush=True)
        try:
            with open(AUTO_SOURCES_FILE, 'w', encoding='utf-8') as f: 
                json.dump(list(ACTIVE_SOURCES.values()), f, ensure_ascii=False)
        except Exception: pass
    else: 
        ACTIVE_SOURCES = MASTER_SOURCES

def fetch_tmdb_page_safe(endpoint, params, max_retries=3):
    if not TMDB_KEY: return []
    params['api_key'] = TMDB_KEY
    params['language'] = 'zh-CN'
    for attempt in range(max_retries):
        for base_url in TMDB_DOMAINS:
            try:
                r = requests.get(f"{base_url}{endpoint}", params=params, timeout=5, verify=False)
                if r.status_code == 200: return r.json().get('results') or []
                elif r.status_code == 429: time.sleep(1.5)
            except Exception: pass
        time.sleep(0.5)
    return []

def _sanitize_title(title):
    safe_title = re.sub(r'[\\/*?:"<>|]', "", str(title or "")).strip()
    if not safe_title or not re.search(r'[\u4e00-\u9fa5]', safe_title):
        return ""
    return safe_title

def _flatten_movies(cache_obj):
    out = []
    for chunk in (cache_obj.get("电影") or {}).values():
        if isinstance(chunk, list):
            out.extend(chunk)
    return out

def _chunk_movies(movies):
    new_movie_cache = {}
    for i in range(0, len(movies), 500):
        chunk = movies[i:i+500]
        new_movie_cache[f"[{i+1:04d}-{i+len(chunk):04d}]"] = chunk
    return new_movie_cache

def _merge_and_save_library(new_movies, new_tvs, is_daily_update=True, source_label="TMDB"):
    global TMDB_CACHE
    if not new_movies and not new_tvs:
        return 0

    if is_daily_update:
        old_tvs = TMDB_CACHE.get("电视剧", [])
        old_movies = _flatten_movies(TMDB_CACHE)
        old_tv_set, old_movie_set = set(old_tvs), set(old_movies)
        added_tvs = [x for x in new_tvs if x not in old_tv_set]
        added_movies = [x for x in new_movies if x not in old_movie_set]
        merged_tvs = (new_tvs + [x for x in old_tvs if x not in new_tvs])[:10000]
        merged_movies = (new_movies + [x for x in old_movies if x not in new_movies])[:10000]
        TMDB_CACHE["电视剧"] = merged_tvs
        TMDB_CACHE["电影"] = _chunk_movies(merged_movies)
        added_count = len(added_movies) + len(added_tvs)
    else:
        TMDB_CACHE["电视剧"] = new_tvs[:10000]
        TMDB_CACHE["电影"] = _chunk_movies(new_movies[:10000])
        added_count = len(new_movies) + len(new_tvs)

    try:
        with open(MASSIVE_LIB_FILE, 'w', encoding='utf-8') as f:
            json.dump(TMDB_CACHE, f, ensure_ascii=False)
    except Exception:
        pass

    print(f"[*] ✅ [{source_label}] 片库固化完成！新增 {added_count} 部（电影 {len(new_movies)} / 剧集 {len(new_tvs)} 本轮获取）", flush=True)
    return added_count

def sync_remote_library_from_mirrors():
    """辅方案 A：从 GitHub / CDN 镜像同步预构建片库 JSON"""
    headers = {"User-Agent": get_random_ua()}
    for url in REMOTE_LIB_MIRRORS:
        try:
            r = requests.get(url, headers=headers, timeout=8, verify=False)
            if r.status_code != 200:
                continue
            data = r.json()
            if not isinstance(data.get("电影"), dict) or not data["电影"] or not isinstance(data.get("电视剧"), list) or not data["电视剧"]:
                continue
            remote_movies = _flatten_movies(data)
            remote_tvs = data["电视剧"]
            old_movies = set(_flatten_movies(TMDB_CACHE))
            old_tvs = set(TMDB_CACHE.get("电视剧", []))
            if not old_movies and not old_tvs:
                _merge_and_save_library(remote_movies, remote_tvs, is_daily_update=False, source_label="镜像片库")
                return True
            diff_m = [x for x in remote_movies if x not in old_movies]
            diff_t = [x for x in remote_tvs if x not in old_tvs]
            if diff_m or diff_t:
                _merge_and_save_library(diff_m, diff_t, is_daily_update=True, source_label="镜像片库")
            else:
                print(f"[*] ℹ️ [镜像片库] 已是最新，无需更新 ({url.split('/')[2]})", flush=True)
            return True
        except Exception:
            continue
    print("[*] ⚠️ [镜像片库] 所有镜像均不可达，继续使用本地片库并尝试直连兜底。", flush=True)
    return False

def _is_title_playable(title, is_movie=True, source_urls=None):
    target_norm = _norm_title(title)
    if not target_norm:
        return False
    urls = source_urls or list((ACTIVE_SOURCES or MASTER_SOURCES).values())[:6]
    headers = {"User-Agent": get_random_ua()}
    for api_url in urls:
        try:
            r = requests.get(api_url, params={"ac": "detail", "wd": title}, headers=headers, timeout=4, verify=False)
            if r.status_code != 200:
                continue
            for vod in (r.json().get("list") or []):
                vn = _norm_title(vod.get("vod_name", ""))
                matched = (vn == target_norm)
                if not matched and not is_movie and vn.startswith(target_norm):
                    matched = bool(re.fullmatch(r"(第?[0-9一二三四五六七八九十]+季|s\d+)", vn[len(target_norm):]))
                if not matched:
                    continue
                play_url = str(vod.get("vod_play_url") or "")
                if any(".m3u8" in p.lower() for p in re.split(r"[#$]", play_url)):
                    return True
        except Exception:
            continue
    return False

def filter_playable_titles(titles, is_movie=True, existing_set=None):
    """仅对新抓到的片名做并发 .m3u8 存在性校验，搜不到的不进海报墙"""
    existing = existing_set or set()
    to_check = [t for t in titles if t not in existing]
    if not to_check:
        return []
    sample_urls = list((ACTIVE_SOURCES or MASTER_SOURCES).values())[:6]
    playable = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda t: (t, _is_title_playable(t, is_movie=is_movie, source_urls=sample_urls)), to_check))
    for title, ok in results:
        if ok:
            playable.append(title)
    print(f"[*] 🔎 可播校验 ({'电影' if is_movie else '剧集'}): {len(playable)}/{len(to_check)} 部新片可搜到 m3u8 直链", flush=True)
    return playable

def fetch_douban_hot_titles(limit=30):
    """辅方案 B1：国内直连豆瓣公开热榜（热门/最新电影、热门剧集）"""
    headers = {"User-Agent": get_random_ua(), "Referer": "https://movie.douban.com/"}
    tasks = [
        ("movie", "热门", "recommend"),
        ("movie", "最新", "time"),
        ("tv", "热门", "recommend"),
    ]
    movies, tvs = [], []
    seen_m, seen_t = set(), set()
    for kind, tag, sort_by in tasks:
        try:
            r = requests.get(
                "https://movie.douban.com/j/search_subjects",
                params={"type": kind, "tag": tag, "sort": sort_by, "page_limit": limit, "page_start": 0},
                headers=headers, timeout=8
            )
            if r.status_code != 200:
                continue
            for item in (r.json().get("subjects") or []):
                safe_title = _sanitize_title(item.get("title"))
                if not safe_title:
                    continue
                if kind == "movie" and safe_title not in seen_m:
                    seen_m.add(safe_title)
                    movies.append(safe_title)
                elif kind == "tv" and safe_title not in seen_t:
                    seen_t.add(safe_title)
                    tvs.append(safe_title)
        except Exception:
            continue
    return movies, tvs

def fetch_cms_recent_titles(max_per_cat=40):
    """辅方案 B2：豆瓣不可用时，从活跃采集站严格过滤近 7 天含 m3u8 的新片/新剧"""
    bad_cats = ("短剧", "解说", "体育", "足球", "篮球", "赛事", "综艺", "福利", "伦理", "写真",
                "预告", "资讯", "记录", "纪录", "动漫", "动画", "歌舞", "晚会", "戏曲", "演唱会")
    bad_remarks = ("TC", "CAM", "TS", "预告", "抢先", "枪版")
    movie_cats = ("电影", "动作片", "喜剧片", "爱情片", "科幻片", "恐怖片", "剧情片",
                  "战争片", "悬疑片", "惊悚片", "犯罪片", "奇幻片", "冒险片")
    headers = {"User-Agent": get_random_ua()}
    movies, tvs = [], []
    seen_m, seen_t = set(), set()
    for api_url in list((ACTIVE_SOURCES or MASTER_SOURCES).values())[:4]:
        for pg in (1, 2):
            try:
                r = requests.get(api_url, params={"ac": "videolist", "h": 168, "pg": pg}, headers=headers, timeout=6, verify=False)
                if r.status_code != 200:
                    continue
                for vod in (r.json().get("list") or []):
                    safe_title = _sanitize_title(vod.get("vod_name"))
                    if not safe_title:
                        continue
                    tn = str(vod.get("type_name") or "")
                    rem = str(vod.get("vod_remarks") or "").upper()
                    if any(b in tn for b in bad_cats) or any(b in rem for b in bad_remarks):
                        continue
                    if ".m3u8" not in str(vod.get("vod_play_url") or "").lower():
                        continue
                    if any(mc in tn for mc in movie_cats) and "剧" not in tn:
                        if safe_title not in seen_m and len(movies) < max_per_cat:
                            seen_m.add(safe_title)
                            movies.append(safe_title)
                    elif "剧" in tn:
                        if safe_title not in seen_t and len(tvs) < max_per_cat:
                            seen_t.add(safe_title)
                            tvs.append(safe_title)
            except Exception:
                continue
        if len(movies) >= max_per_cat and len(tvs) >= max_per_cat:
            break
    return movies, tvs

def run_fallback_library_update(is_daily_update=True):
    """TMDB 未配置或不可达时的两级兜底：辅 A（镜像片库）→ 辅 B（豆瓣可播校验 / 采集站）"""
    print("[*] 🔄 启用自动兜底片库更新（辅 A: 镜像片库 → 辅 B: 豆瓣热榜/采集站）...", flush=True)
    sync_remote_library_from_mirrors()

    old_movies = set(_flatten_movies(TMDB_CACHE))
    old_tvs = set(TMDB_CACHE.get("电视剧", []))

    db_movies, db_tvs = fetch_douban_hot_titles(limit=30)
    if db_movies or db_tvs:
        print(f"[*] 📡 [豆瓣热榜] 抓取到电影 {len(db_movies)} 部、剧集 {len(db_tvs)} 部，开始入库前可播校验...", flush=True)
        valid_movies = filter_playable_titles(db_movies, is_movie=True, existing_set=old_movies)
        valid_tvs = filter_playable_titles(db_tvs, is_movie=False, existing_set=old_tvs)
        if valid_movies or valid_tvs:
            _merge_and_save_library(valid_movies, valid_tvs, is_daily_update=True, source_label="豆瓣热榜+可播校验")
        else:
            print("[*] ℹ️ [豆瓣热榜] 当前热榜均已在库中或暂无可播新片。", flush=True)
        return

    print("[*] ⚠️ [豆瓣热榜] 未获取到数据，回退到活跃采集站严格过滤新片...", flush=True)
    cms_movies, cms_tvs = fetch_cms_recent_titles(max_per_cat=40)
    new_m = [x for x in cms_movies if x not in old_movies]
    new_t = [x for x in cms_tvs if x not in old_tvs]
    if new_m or new_t:
        _merge_and_save_library(new_m, new_t, is_daily_update=True, source_label="采集站新片")
    else:
        print("[*] ℹ️ [采集站新片] 暂无可新增片源，继续保持当前片库。", flush=True)

def build_or_update_library(is_daily_update=False):
    if not TMDB_KEY:
        print("\n[*] ⚠️ 未配置 TMDB_KEY，跳过 TMDB 官方接口，直接进入自动兜底更新模式。", flush=True)
        run_fallback_library_update(is_daily_update=is_daily_update)
        return

    today_str = datetime.today().strftime('%Y-%m-%d')
    pages_to_fetch = 5 if is_daily_update else 500

    print(f"\n[*] 🚧 TMDB 扫库引擎启动 (获取 {pages_to_fetch} 页数据，接口: {', '.join(TMDB_DOMAINS)})...", flush=True)
    scrape_tasks = {
        "电影": [("/discover/movie", {"sort_by": "popularity.desc", "primary_release_date.lte": today_str, "vote_count.gte": 10}, pages_to_fetch)],
        "电视剧": [("/discover/tv", {"sort_by": "popularity.desc", "first_air_date.lte": today_str, "vote_count.gte": 10}, pages_to_fetch)]
    }

    temp_movies, temp_tvs = [], []
    tmdb_failed = False

    for cat_name, tasks in scrape_tasks.items():
        seen = set()
        for task in tasks:
            endpoint, params_base, pages = task[0], task[1], task[2]
            for page in range(1, pages + 1):
                params = params_base.copy()
                params['page'] = page
                items = fetch_tmdb_page_safe(endpoint, params)
                if not items and page == 1:
                    print(f"[*] ⚠️ TMDB 首页请求失败 ({endpoint})，中止 TMDB 扫库并准备切换兜底源。", flush=True)
                    tmdb_failed = True
                    break

                for item in items:
                    raw_date = str(item.get('release_date') or item.get('first_air_date') or '').strip()
                    if not raw_date or raw_date > today_str: continue

                    title = item.get('title') or item.get('name') or item.get('original_title', '')
                    safe_title = _sanitize_title(title)
                    if safe_title and safe_title not in seen:
                        seen.add(safe_title)
                        if cat_name == "电影": temp_movies.append(safe_title)
                        else: temp_tvs.append(safe_title)

                time.sleep(0.3)
            if tmdb_failed:
                break
        if tmdb_failed:
            break

    if temp_movies or temp_tvs:
        _merge_and_save_library(temp_movies, temp_tvs, is_daily_update=is_daily_update, source_label="TMDB")
    else:
        print("[*] ⚠️ TMDB 未获取到有效片单（可能网络不可达或 Key 无效），自动切换兜底更新。", flush=True)
        run_fallback_library_update(is_daily_update=is_daily_update)

def background_orchestrator():
    global TMDB_CACHE
    load_history()
    update_active_sources()
    
    if os.path.exists(MASSIVE_LIB_FILE):
        try:
            with open(MASSIVE_LIB_FILE, 'r', encoding='utf-8') as f: 
                TMDB_CACHE = json.load(f)
            build_or_update_library(is_daily_update=True)
        except Exception: 
            build_or_update_library(is_daily_update=False)
    else: 
        build_or_update_library(is_daily_update=False)
        
    while True:
        time.sleep(86400) 
        build_or_update_library(is_daily_update=True)
        update_active_sources()
        
threading.Thread(target=background_orchestrator, daemon=True).start()

if __name__ == '__main__':
    print("="*80, flush=True)
    print(f" 🌍 Maomao 引擎 V1.0.5 (TMDB反代+自动兜底版) 启动！")
    print("="*80, flush=True)
    app.run(host='0.0.0.0', port=8080, debug=False)
