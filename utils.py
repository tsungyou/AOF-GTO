import pandas as pd
import re
import os
import numpy as np
import json
import matplotlib.pyplot as plt
RANK_ORDER = {
    "A": 14,
    "K": 13,
    "Q": 12,
    "J": 11,
    "T": 10,
    "9": 9,
    "8": 8,
    "7": 7,
    "6": 6,
    "5": 5,
    "4": 4,
    "3": 3,
    "2": 2,
}



def parse_hero_hand_to_169(hand_string):
    """將實戰的 "[Ah Kd]" 完美轉化為 "AKo" 格式"""
    if not isinstance(hand_string, str) or hand_string == "Unknown":
        return None
    try:
        # 使用正規表達式抓取點數與花色，去掉中括號
        cards = re.findall(r"([2-9TJQKA])([shcd])", hand_string)
        if len(cards) < 2:
            return None

        r1, s1 = cards[0]
        r2, s2 = cards[1]

        # 比較點數大小，大者在前
        if RANK_ORDER[r1] >= RANK_ORDER[r2]:
            hand_cards_string = r1 + r2
        else:
            hand_cards_string = r2 + r1

        # 加上同花 (s) 或 不同花 (o) 後綴
        if r1 == r2:
            pass  # 對子不加後綴
        elif s1 == s2:
            hand_cards_string += "s"
        else:
            hand_cards_string += "o"

        return hand_cards_string
    except Exception as e:
        print(e)
        return None

def parse_poker_hands(hand_history_list):
    parsed_results = []
    
    # 預先編譯正則表達式以提高效率
    hand_id_re = re.compile(r"Poker Hand #(\w+):")
    table_re = re.compile(r"Table '(.*?)'")
    time_re = re.compile(r"- (\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})")
    cards_re = re.compile(r"Dealt to Hero \[(.*?)\]")
    pos_re = re.compile(r"Seat \d+: Hero \((.*?)\)")
    
    # 💡 新增：抓取對手秀牌的正則表達式 (排除 Hero)
    # 匹配範例: "878852da: shows [7c As]" -> Group(1): 878852da, Group(2): 7c As
    opp_show_re = re.compile(r"^([^:\s]+):\s+shows\s+\[(.*?)\]")
    
    for idx, hand_text in enumerate(hand_history_list, 1):
        if not hand_text.strip():
            continue
            
        lines = [line.strip() for line in hand_text.strip().split('\n') if line.strip()]
        if not lines:
            continue
            
        first_line = lines[0]
        second_line = lines[1] if len(lines) > 1 else ""
        
        hand_id = "Unknown"
        hand_id_match = hand_id_re.search(first_line)
        if hand_id_match:
            hand_id = hand_id_match.group(1)
            
        hand_time = "Unknown"
        time_match = time_re.search(first_line)
        if time_match:
            hand_time = time_match.group(1)
            
        table_name = "Unknown"
        table_match = table_re.search(second_line)
        if table_match:
            table_name = table_match.group(1)

        hero_cards = "Unknown"
        hero_position = "Unknown"
        hero_actions = []
        hero_result = "Unknown"
        
        # 💡 新增：用來存放這手牌所有攤牌對手的宣告
        opponents_cards = {}
        
        in_hole_cards = False
        in_summary = False
        
        for line in lines:
            # 抓取拿到什麼牌
            if "Dealt to Hero" in line:
                cards_match = cards_re.search(line)
                if cards_match:
                    hero_cards = cards_match.group(1)
            
            # 💡 新增：在 SUMMARY 之前，如果有人 show 牌就記錄下來
            if ": shows [" in line and not line.startswith("Hero:"):
                opp_match = opp_show_re.search(line)
                if opp_match:
                    opp_name = opp_match.group(1)
                    opp_hand = opp_match.group(2)
                    opponents_cards[opp_name] = parse_hero_hand_to_169(opp_hand)

            # 區間標記：進入翻前/翻後動作區
            if "*** HOLE CARDS ***" in line:
                in_hole_cards = True
                continue
            if line.startswith("***") and not "*** HOLE CARDS ***" in line:
                in_hole_cards = False
                
            # 2. 紀錄 Hero 做了什麼事
            if in_hole_cards and line.startswith("Hero:") and not "shows" in line:
                action = line.replace("Hero:", "").strip()
                hero_actions.append(action)
                
            # 區間標記：進入結算區
            if "*** SUMMARY ***" in line:
                in_summary = True
                continue
                
            # 3. 從 Summary 抓取 Hero 的位置與最終結果
            if in_summary and line.startswith("Seat") and "Hero" in line:
                pos_match = pos_re.search(line)
                if pos_match:
                    hero_position = pos_match.group(1)
                
                if "won" in line or "collected" in line:
                    result_detail = line.split("Hero")[1].strip()
                    hero_result = f"贏 ({result_detail})"
                elif "lost" in line:
                    result_detail = line.split("Hero")[1].strip()
                    hero_result = f"輸 ({result_detail})"
                elif "folded" in line:
                    hero_result = "棄牌"

        action_summary = " -> ".join(hero_actions) if hero_actions else "無動作 (直接獲勝或蓋牌)"

        parsed_results.append({
            "手牌ID": hand_id,
            "牌桌": table_name,
            "time": hand_time,
            "位置": hero_position,
            "hands": parse_hero_hand_to_169(hero_cards),
            "做的動作": action_summary,
            "結果": hero_result,
            # 💡 新增欄位：如果想直接存 dict 可以留著，如果要存成 CSV 建議用 json.dumps(opponents_cards) 轉成字串
            "對手牌型": opponents_cards if opponents_cards else None 
        })
        
    return parsed_results

# columns
def profit(row, rake, all_in_size):
    if row['勝負'] == "棄牌":
        if row['位置'] == "big blind":
            profit = -rake-0.1
        elif row['位置'] == "small blind":
            profit = -rake-0.05
        else:
            profit = -rake
    elif row['勝負'] == "贏":
        outcome_str = row['結果']
        profit = float(re.findall(r"\$(\d+\.?\d*)", outcome_str)[0]) - rake
        
        # 贏 ((small blind) collected ($0.2)), get numbers after $
        if row['對手牌型'] is not None:
            profit -= all_in_size
        else:
            # every other else folded
            profit -= 0
    else:
        profit = -rake-all_in_size
    return profit

def get_all_hands_df(HAND_HISTORY):
    all_hands_data = []
    for file in os.listdir(HAND_HISTORY)[:]:
        with open(os.path.join(HAND_HISTORY, file), "r") as f:
            # print(file)
            h = f.read()        
            hands = h.split("\n\n\n")
            data = parse_poker_hands(hands)
            all_hands_data.extend(data)
            
    df = pd.DataFrame(all_hands_data)
    df.set_index('time', inplace=True)
    df["勝負"] = df["結果"].apply(lambda x: x.split(" ")[0] if isinstance(x, str) else x)
    df['profit'] = df.apply(profit, args=(0.02, 1), axis=1)
    
    return df.copy()

def profit_grouped_by_hands(df):
    list_ = []
    positions = df['hands'].unique()
    for p in positions:
        df_filtered = df[df['hands'] == p].copy()
        
        cumsum_profit = df_filtered['profit'].cumsum()
        list_.append((p, len(df_filtered), df_filtered['profit'].mean(), cumsum_profit.iloc[-1]))
    return pd.DataFrame(list_, columns=["hands", "frequency", "mean_profit", "cumsum_profit"]).sort_values(by="cumsum_profit", ascending=False)

def profit_grouped_by_position(df):

    positions = df['位置'].unique()
    for p in positions:
        df_filtered = df[df['位置'] == p].copy()
        df_filtered['profit'].cumsum().plot(label=p)
        print(p, len(df_filtered), "mean:", df_filtered['profit'].mean())

    plt.legend()
    plt.show()
    return None

