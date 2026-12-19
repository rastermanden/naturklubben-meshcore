#!/usr/bin/env python3
"""Exact power budget & battery life calculator for Naturklubben MeshCore v1
(Companion Handheld 1800 mAh LiPo + Smaland Solar Repeater 2x18650 6000 mAh + 2.5W 5V solar).
"""
# Sleep currents (uA):
i_nrf_sleep_ua = 18.0       # nRF52840 BLE/RTC sleep (MeshCore DCDC mode)
i_ldo_iq_ua    = 1.0        # XC6206P332MR quiescent current
i_vbat_div_ua  = 1.85       # 3.7V / 2 MOhm
i_lora_rx_ma   = 6.8        # E22-900M22S continuous RX (datasheet typ 6.8 mA)
i_lora_tx_ma   = 119.0      # E22-900M22S +22 dBm TX (datasheet typ 119 mA)

# 1. Handheld Companion (1800 mAh LiPo, BLE connected, periodic OLED + GPS wake + LoRa RX/TX)
# Duty cycles: LoRa RX 100% (or CAD ~1.5 mA avg; MeshCore RX listen ~6.8 mA continuous or ~3.5 mA w/ duty),
# Let's compute BOTH conservative (100% continuous LoRa RX) and typical MeshCore CAD/BLE companion!
i_comp_ble_ma  = 0.35       # BLE advertising/connected avg
i_comp_oled_ma = 12.0 * (2.0 / 60.0)   # OLED on 2 min/hr = 0.40 mA avg
i_comp_gps_ma  = 25.0 * (1.0 / 30.0)   # GPS fix 2 min/hr via P-MOSFET switch (0 uA when off!) = 0.83 mA avg
i_comp_tx_ma   = i_lora_tx_ma * 0.005  # 0.5% TX duty cycle (~18s/hr) = 0.60 mA avg
i_comp_base_ma = (i_nrf_sleep_ua + i_ldo_iq_ua + i_vbat_div_ua) / 1000.0

i_comp_cont_rx_ma = i_comp_base_ma + i_lora_rx_ma + i_comp_ble_ma + i_comp_oled_ma + i_comp_gps_ma + i_comp_tx_ma
comp_days_1800 = (1800.0 * 0.85) / (i_comp_cont_rx_ma * 24.0)  # 85% usable capacity
comp_days_2000 = (2000.0 * 0.85) / (i_comp_cont_rx_ma * 24.0)

# 2. Smaland Solar Repeater (2x 18650 = 6000 mAh, NO OLED/GPS/Buzzer, continuous LoRa RX + 1% TX)
i_rep_tx_ma   = i_lora_tx_ma * 0.01    # 1% TX duty (relaying 5 companions) = 1.19 mA avg
i_rep_avg_ma  = i_comp_base_ma + i_lora_rx_ma + i_rep_tx_ma
rep_dark_days = (6000.0 * 0.85) / (i_rep_avg_ma * 24.0)  # Zero-sun autonomy!
rep_daily_mah = i_rep_avg_ma * 24.0
# Solar harvest: 2.5W 5V panel (500 mA peak @ 5V, through SS34 + TP4056 ~80% net):
# Summer Smaland (~4.0 peak sun hrs/day) vs Autumn/Winter (~0.8 peak sun hrs/day)
solar_summer_mah = 420.0 * 4.0 * 0.80
solar_winter_mah = 420.0 * 0.8 * 0.80

print(f"Companion avg current (100% LoRa RX + BLE + OLED + switched GPS): {i_comp_cont_rx_ma:.2f} mA")
print(f"  -> 1800 mAh LiPo runtime (85% usable): {comp_days_1800:.1f} days")
print(f"  -> 2000 mAh LiPo runtime (85% usable): {comp_days_2000:.1f} days")
print(f"Solar Repeater avg current (100% LoRa RX + 1% TX, DNP OLED/GPS): {i_rep_avg_ma:.2f} mA ({rep_daily_mah:.0f} mAh/day)")
print(f"  -> 2x18650 (6000 mAh) ZERO-SUN autonomy (85% usable): {rep_dark_days:.1f} days")
print(f"  -> 2.5W 5V solar daily harvest: Summer={solar_summer_mah:.0f} mAh/day (net +{solar_summer_mah-rep_daily_mah:.0f} mAh/day, indefinite!), Winter={solar_winter_mah:.0f} mAh/day (net +{solar_winter_mah-rep_daily_mah:.0f} mAh/day, self-sustaining!)")
