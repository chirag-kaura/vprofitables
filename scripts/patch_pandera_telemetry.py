with open('core/validation/pandera_schemas.py', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''        dropped_count = initial_len - len(validated_df)
        return validated_df, dropped_count'''

replacement = '''        dropped_count = initial_len - len(validated_df)
        try:
            from core.telemetry import record_pandera_metrics
            record_pandera_metrics(validated_count=len(validated_df), dropped_count=dropped_count, reason="pandera_validation")
        except Exception:
            pass
        return validated_df, dropped_count'''

if target in content:
    content = content.replace(target, replacement, 1)
    with open('core/validation/pandera_schemas.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('SUCCESSFULLY_INSTRUMENTED_PANDERA')
else:
    print('TARGET_NOT_FOUND')
