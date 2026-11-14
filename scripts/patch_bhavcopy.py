with open('download_equity_bhavcopy.py', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''    td_str = trade_date.strftime("%Y-%m-%d")'''

replacement = '''    td_str = trade_date.strftime("%Y-%m-%d")
    # Proactively check weekend dates
    try:
        from core.validation.pandera_schemas import _is_not_weekend
        import pandas as pd
        if not _is_not_weekend(pd.Series([td_str])).iloc[0]:
            print(f"  [Pandera] Skipping weekend bhavcopy date: {td_str}")
            return 0
    except Exception:
        pass'''

if target in content:
    content = content.replace(target, replacement, 1)
    with open('download_equity_bhavcopy.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('SUCCESSFULLY_INJECTED_BHAVCOPY')
else:
    print('BHAVCOPY_TARGET_NOT_FOUND')
