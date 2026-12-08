/**
 * @file agenic_order_attest_guard.c
 * @brief Agenic E-Commerce Platform — Edge Hardware Order Attestation & Zero-PII Tokenizer
 * @copyright Copyright (c) 2026 Old-Time Vibes LLC. All rights reserved.
 *            Sole Human Inventor & Principal Architect: Stanley Joseph Brown
 *            Ponca City & McCord, Oklahoma | https://genxnext.online | Oldtimevibes1@gmail.com
 *            USPTO Patent Priority Ref: USPTO-EXP-OTV-R2IO-2026-01
 * @license Commercial use governed by Old-Time Vibes LLC LICENSE.md.
 *          Incorporates Espressif ESP-IDF / mbedTLS (Apache-2.0).
 */

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

#define AGENIC_ORDER_MAGIC          0x4147454EU /* "AGEN" */
#define SHA256_BYTES                32
#define ED25519_SIG_BYTES           64

typedef enum {
    GATEWAY_DIRECT_B2B_HW   = 0x01, /* Medical Supercomputers, R2IO Moonwalker, Beast TV */
    GATEWAY_PRINTFUL_POD    = 0x02, /* Apparel & Embroidered Beanies */
    GATEWAY_PRINTIFY_POD    = 0x03, /* Custom Print-on-Demand Merch */
    GATEWAY_KUNAKI_MEDIA    = 0x04, /* Pressed Vinyl, CDs & Physical Media */
    GATEWAY_WALMART_AMAZON  = 0x05  /* Retail Marketplace Fulfillment Bridge */
} agenic_fulfillment_rail_t;

typedef struct {
    uint32_t                  magic;
    agenic_fulfillment_rail_t rail;
    char                      product_id[32];
    char                      product_number[32];
    uint32_t                  quantity;
    uint64_t                  monotonic_order_seq;
    uint8_t                   zero_pii_session_sha256[SHA256_BYTES];
    uint8_t                   efuse_order_sig[ED25519_SIG_BYTES];
    bool                      pii_scrubbed_on_device;
} agenic_attested_order_t;

/* Hardware eFuse Signing & SHA-256 Hooks (ESP32-S3 / RK3588 Secure Enclave) */
extern void hw_sha256_digest(const void *data, size_t len, uint8_t out_hash[SHA256_BYTES]);
extern bool hw_efuse_ed25519_sign(const void *data, size_t len, uint8_t out_sig[ED25519_SIG_BYTES]);

/**
 * @brief Mints a Zero-PII SHA-256 idempotency token and hardware Ed25519 signature for
 *        Agenic e-commerce fulfillment across Printful, Printify, Kunaki, Walmart, Amazon,
 *        or direct B2B hardware contracts without exposing raw customer PII on the edge bus.
 */
bool agenic_mint_attested_order_token(
    agenic_attested_order_t *ord,
    agenic_fulfillment_rail_t rail,
    const char *product_id,
    const char *product_number,
    uint32_t quantity,
    uint64_t seq
) {
    if (!ord || !product_id || !product_number || quantity == 0) {
        return false;
    }

    memset(ord, 0, sizeof(*ord));
    ord->magic = AGENIC_ORDER_MAGIC;
    ord->rail = rail;
    strncpy(ord->product_id, product_id, sizeof(ord->product_id) - 1);
    strncpy(ord->product_number, product_number, sizeof(ord->product_number) - 1);
    ord->quantity = quantity;
    ord->monotonic_order_seq = seq;

    /* Hash non-PII SKU + quantity + monotonic sequence */
    size_t hash_span = offsetof(agenic_attested_order_t, zero_pii_session_sha256);
    hw_sha256_digest(ord, hash_span, ord->zero_pii_session_sha256);

    /* Sign order header + digest using device eFuse private key */
    size_t sign_span = offsetof(agenic_attested_order_t, efuse_order_sig);
    if (!hw_efuse_ed25519_sign(ord, sign_span, ord->efuse_order_sig)) {
        return false;
    }

    ord->pii_scrubbed_on_device = true;
    return true;
}
