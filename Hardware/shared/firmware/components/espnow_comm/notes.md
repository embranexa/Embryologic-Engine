== [ getting MAC address]

esp_wifi_get_mac()
- default: uses randomized MAC address for STA
    - can be explicitly set using esp_wifi_set_mac()
- address resets for every flash
    -> breaks peer registration
    - benefit: prevents tracking

esp_efuse_mac_get_default()
- returns factory-burned MAC
    -> always the same