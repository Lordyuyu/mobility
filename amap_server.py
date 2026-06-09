import os
import json
import httpx
from typing import Any
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("AmapServer")

AMAP_API_BASE = "https://restapi.amap.com/v3"
API_KEY = os.getenv("AMAP_API_KEY", "")
USER_AGENT = "amap-mcp-server/1.0"

AMAP_CITY_MAP = {
    "北京": "110000", "上海": "310000", "广州": "440100", "深圳": "440300",
    "杭州": "330100", "成都": "510100", "武汉": "420100", "南京": "320100",
    "重庆": "500000", "天津": "120000", "苏州": "320500", "西安": "610100",
    "长沙": "430100", "郑州": "410100", "东莞": "441900", "青岛": "370200",
    "沈阳": "210100", "宁波": "330200", "昆明": "530100", "大连": "210200",
    "厦门": "350200", "合肥": "340100", "佛山": "440600", "福州": "350100",
    "哈尔滨": "230100", "济南": "370100", "温州": "330300", "长春": "220100",
    "石家庄": "130100", "常州": "320400", "泉州": "350500", "南宁": "450100",
    "贵阳": "520100", "南昌": "360100", "太原": "140100", "烟台": "370600",
    "嘉兴": "330400", "南通": "320600", "金华": "330700", "珠海": "440400",
    "惠州": "441300", "徐州": "320300", "海口": "460100", "乌鲁木齐": "650100",
    "绍兴": "330600", "中山": "442000", "台州": "331000", "兰州": "620100",
}


async def _amap_get(path: str, params: dict[str, Any]) -> dict[str, Any]:
    params["key"] = API_KEY
    params["output"] = "JSON"
    headers = {"User-Agent": USER_AGENT}
    url = f"{AMAP_API_BASE}{path}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params, headers=headers, timeout=15.0)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            return {"status": "0", "info": f"HTTP 错误: {e.response.status_code}"}
        except Exception as e:
            return {"status": "0", "info": f"请求失败: {str(e)}"}


@mcp.tool()
async def search_poi(keywords: str, city: str = "", page: int = 1, page_size: int = 10) -> str:
    """
    搜索兴趣点（POI），如餐厅、酒店、加油站、景点等。
    :param keywords: 搜索关键词，如"火锅"、"天安门"、"充电站"
    :param city: 城市名称（可选），如"北京"，不传则全国范围搜索
    :param page: 页码，默认1
    :param page_size: 每页数量，默认10，最大25
    :return: POI 搜索结果列表
    """
    data = await _amap_get("/place/text", {
        "keywords": keywords,
        "city": city,
        "offset": min(page_size, 25),
        "page": page,
        "extensions": "base"
    })

    if data.get("status") != "1":
        return f"搜索失败: {data.get('info', '未知错误')}"

    pois = data.get("pois", [])
    if not pois:
        return f"未找到与「{keywords}」相关的结果。"

    count = data.get("count", "0")
    lines = [f"找到 {count} 个结果（当前第 {page} 页）:\n"]
    for i, poi in enumerate(pois, 1):
        name = poi.get("name", "未知")
        address = poi.get("address", "暂无地址")
        distance = poi.get("distance", "")
        dist_str = f" | 距离: {distance}米" if distance else ""
        lines.append(f"{i}. {name}\n   地址: {address}{dist_str}")
        if poi.get("tel"):
            lines.append(f"   电话: {poi['tel']}")
        lines.append("")

    return "\n".join(lines)


@mcp.tool()
async def geocode(address: str, city: str = "") -> str:
    """
    地理编码：将详细地址转换为经纬度坐标。
    :param address: 详细地址，如"北京市朝阳区望京SOHO"
    :param city: 所在城市（可选），如"北京"
    :return: 经纬度坐标与格式化地址
    """
    data = await _amap_get("/geocode/geo", {
        "address": address,
        "city": city,
        "batch": "false"
    })

    if data.get("status") != "1":
        return f"地理编码失败: {data.get('info', '未知错误')}"

    geocodes = data.get("geocodes", [])
    if not geocodes:
        return f"未找到地址「{address}」的坐标信息。"

    g = geocodes[0]
    location = g.get("location", "")
    formatted = g.get("formatted_address", address)
    level = g.get("level", "")

    return (
        f"📍 {formatted}\n"
        f"🌐 坐标: {location}\n"
        f"📌 精度等级: {level}\n"
    )


@mcp.tool()
async def reverse_geocode(location: str, radius: int = 100) -> str:
    """
    逆地理编码：将经纬度坐标转换为详细地址信息。
    :param location: 经纬度坐标，格式如 "116.397428,39.90923"（经度,纬度）
    :param radius: 搜索半径（米），默认100米
    :return: 详细地址及周边POI信息
    """
    data = await _amap_get("/geocode/regeo", {
        "location": location,
        "radius": radius,
        "extensions": "all"
    })

    if data.get("status") != "1":
        return f"逆地理编码失败: {data.get('info', '未知错误')}"

    regeocode = data.get("regeocode", {})
    formatted = regeocode.get("formatted_address", "未知地址")
    address_component = regeocode.get("addressComponent", {})

    province = address_component.get("province", "")
    city = address_component.get("city", "")
    district = address_component.get("district", "")
    street = address_component.get("streetNumber", {}).get("street", "")
    street_number = address_component.get("streetNumber", {}).get("number", "")

    result = f"📍 {formatted}\n"
    if province:
        result += f"🏙 省市: {province} {city} {district}\n"
    if street:
        result += f"🛣 街道: {street}{street_number}\n"

    pois = regeocode.get("pois", [])
    if pois:
        result += "\n附近POI:\n"
        for i, poi in enumerate(pois[:5], 1):
            result += f"  {i}. {poi.get('name', '')} ({poi.get('distance', '')}m)\n"

    biz_areas = regeocode.get("businessAreas", [])
    if biz_areas:
        areas = ", ".join([b.get("businessArea", "") for b in biz_areas if b.get("businessArea")])
        if areas:
            result += f"\n🏢 商圈: {areas}\n"

    return result


@mcp.tool()
async def driving_route(origin: str, destination: str, city: str = "", strategy: int = 0) -> str:
    """
    驾车路径规划：查询两个地点之间的驾车路线。
    :param origin: 起点，可以是地址（如"北京站"）或经纬度（如"116.397428,39.90923"）
    :param destination: 终点，同上
    :param city: 所在城市（可选），如"北京"
    :param strategy: 驾车策略（0-速度最快，1-费用最少，2-距离最短，3-不走高速，4-躲避拥堵，5-高速优先）
    :return: 驾车路线详情
    """
    params: dict[str, Any] = {
        "origin": origin,
        "destination": destination,
        "strategy": strategy,
        "extensions": "all",
    }
    if city:
        params["city"] = city
    if "," not in origin:
        params["city"] = params.get("city") or origin
        geo = await _amap_get("/geocode/geo", {"address": origin, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["origin"] = geo["geocodes"][0]["location"]
    if "," not in destination:
        geo = await _amap_get("/geocode/geo", {"address": destination, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["destination"] = geo["geocodes"][0]["location"]

    data = await _amap_get("/direction/driving", params)

    if data.get("status") != "1":
        return f"驾车路线规划失败: {data.get('info', '未知错误')}"

    route = data.get("route", {})
    paths = route.get("paths", [])
    if not paths:
        return "未找到驾车路线。"

    path = paths[0]
    distance = int(path.get("distance", 0))
    duration = int(path.get("duration", 0))
    tolls = path.get("tolls", "0")
    steps = path.get("steps", [])

    km = distance / 1000
    mins = duration // 60
    hours = mins // 60
    mins_remain = mins % 60
    time_str = f"{hours}小时{mins_remain}分钟" if hours > 0 else f"{mins}分钟"

    result = (
        f"🚗 驾车路线规划完成\n"
        f"📏 全程: {km:.1f} 公里\n"
        f"⏱ 预计: {time_str}\n"
        f"💰 费用: {tolls} 元\n\n"
        f"详细路线:\n"
    )

    strategy_names = ["速度最快", "费用最少", "距离最短", "不走高速", "躲避拥堵", "高速优先"]
    result += f"策略: {strategy_names[strategy] if strategy < len(strategy_names) else '默认'}\n\n"

    for i, step in enumerate(steps[:20], 1):
        instruction = step.get("instruction", "")
        step_dist = int(step.get("distance", 0))
        step_dur = int(step.get("duration", 0))
        result += f"  {i}. {instruction} ({step_dist:.0f}m, {step_dur}秒)\n"

    if len(steps) > 20:
        result += f"  ... 共 {len(steps)} 个步骤\n"

    return result


@mcp.tool()
async def transit_route(origin: str, destination: str, city: str = "") -> str:
    """
    公交路径规划：查询两个地点之间的公共交通路线。
    :param origin: 起点（地址或经纬度）
    :param destination: 终点（地址或经纬度）
    :param city: 所在城市，如"北京"
    :return: 公交路线详情
    """
    params: dict[str, Any] = {
        "origin": origin,
        "destination": destination,
        "city": city,
        "extensions": "all",
    }
    if "," not in origin:
        geo = await _amap_get("/geocode/geo", {"address": origin, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["origin"] = geo["geocodes"][0]["location"]
            params["city_origin"] = params["origin"]
    if "," not in destination:
        geo = await _amap_get("/geocode/geo", {"address": destination, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["destination"] = geo["geocodes"][0]["location"]
            params["city_destination"] = params["destination"]

    if not city:
        city = "北京"
    params["city"] = city

    data = await _amap_get("/direction/transit/integrated", params)

    if data.get("status") != "1":
        return f"公交路线规划失败: {data.get('info', '未知错误')}"

    route = data.get("route", {})
    transits = route.get("transits", [])
    if not transits:
        return "未找到公交路线。"

    result = "🚌 公交路线规划完成\n\n"
    for i, transit in enumerate(transits[:3], 1):
        cost = transit.get("cost", "?")
        duration = int(transit.get("duration", 0))
        walking_dist = int(transit.get("walking_distance", 0))
        segments = transit.get("segments", [])

        mins = duration // 60
        result += f"--- 方案 {i} ---\n"
        result += f"💰 费用: {cost} 元 | ⏱ 预计: {mins} 分钟 | 🚶 步行: {walking_dist}米\n"

        for seg in segments:
            bus = seg.get("bus", {})
            walking = seg.get("walking", {})
            subway = seg.get("subway", {})

            if bus.get("buslines"):
                line = bus["buslines"][0]
                dep_stop = line.get("departure_stop", {}).get("name", "")
                arr_stop = line.get("arrival_stop", {}).get("name", "")
                line_name = line.get("name", "")
                num_stops = line.get("via_num", 0)
                result += f"  🚌 乘坐 {line_name}: {dep_stop} → {arr_stop} ({num_stops}站)\n"
            if subway.get("subwaylines"):
                line = subway["subwaylines"][0]
                dep_stop = line.get("departure_stop", {}).get("name", "")
                arr_stop = line.get("arrival_stop", {}).get("name", "")
                line_name = line.get("name", "")
                num_stops = line.get("via_num", 0)
                result += f"  🚇 乘坐 {line_name}: {dep_stop} → {arr_stop} ({num_stops}站)\n"
            if walking.get("distance"):
                result += f"  🚶 步行 {walking['distance']}米\n"
        result += "\n"

    return result


@mcp.tool()
async def walking_route(origin: str, destination: str, city: str = "") -> str:
    """
    步行路径规划：查询两个地点之间的步行路线。
    :param origin: 起点（地址或经纬度）
    :param destination: 终点（地址或经纬度）
    :param city: 所在城市（可选）
    :return: 步行路线详情
    """
    params: dict[str, Any] = {
        "origin": origin,
        "destination": destination,
    }
    if "," not in origin:
        geo = await _amap_get("/geocode/geo", {"address": origin, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["origin"] = geo["geocodes"][0]["location"]
    if "," not in destination:
        geo = await _amap_get("/geocode/geo", {"address": destination, "city": city, "batch": "false"})
        if geo.get("status") == "1" and geo.get("geocodes"):
            params["destination"] = geo["geocodes"][0]["location"]

    data = await _amap_get("/direction/walking", params)

    if data.get("status") != "1":
        return f"步行路线规划失败: {data.get('info', '未知错误')}"

    route = data.get("route", {})
    paths = route.get("paths", [])
    if not paths:
        return "未找到步行路线。"

    path = paths[0]
    distance = int(path.get("distance", 0))
    duration = int(path.get("duration", 0))
    steps = path.get("steps", [])

    mins = duration // 60
    result = (
        f"🚶 步行路线规划完成\n"
        f"📏 全程: {distance} 米\n"
        f"⏱ 预计: {mins} 分钟\n\n"
        f"详细路线:\n"
    )

    for i, step in enumerate(steps[:15], 1):
        instruction = step.get("instruction", "")
        step_dist = int(step.get("distance", 0))
        result += f"  {i}. {instruction} ({step_dist}米)\n"

    if len(steps) > 15:
        result += f"  ... 共 {len(steps)} 个步骤\n"

    return result


@mcp.tool()
async def amap_weather(city: str, extensions: str = "base") -> str:
    """
    通过高德地图查询指定城市天气预报。
    :param city: 城市名，如"北京"、"上海"、"广州"等
    :param extensions: "base"返回实时天气，"all"返回3天预报
    :return: 天气信息
    """
    city_code = AMAP_CITY_MAP.get(city, "")
    if not city_code:
        return f"暂不支持城市「{city}」的查询，支持的城市: {', '.join(AMAP_CITY_MAP.keys())}"

    data = await _amap_get("/weather/weatherInfo", {
        "city": city_code,
        "extensions": extensions
    })

    if data.get("status") != "1":
        return f"天气查询失败: {data.get('info', '未知错误')}"

    result = f"🌤 {city}天气\n\n"

    if extensions == "base":
        lives = data.get("lives", [])
        if lives:
            l = lives[0]
            result += (
                f"🌡 温度: {l.get('temperature', 'N/A')}°C\n"
                f"🌤 天气: {l.get('weather', 'N/A')}\n"
                f"💨 风向: {l.get('winddirection', 'N/A')} {l.get('windpower', 'N/A')}级\n"
                f"💧 湿度: {l.get('humidity', 'N/A')}%\n"
            )
    else:
        forecasts = data.get("forecasts", [])
        if forecasts:
            f = forecasts[0]
            result += f"📅 {f.get('reporttime', '')}\n\n"
            for cast in f.get("casts", []):
                date = cast.get("date", "")
                day = cast.get("dayweather", "")
                night = cast.get("nightweather", "")
                day_temp = cast.get("daytemp", "")
                night_temp = cast.get("nighttemp", "")
                day_wind = cast.get("daywind", "")
                result += (
                    f"📆 {date}\n"
                    f"  白天: {day} {day_temp}°C, {day_wind}\n"
                    f"  夜间: {night} {night_temp}°C\n\n"
                )

    return result


if __name__ == "__main__":
    mcp.run(transport='stdio')
