/* SPDX-License-Identifier: MIT
 * Transform 204, mw_xml_monotonic_id_ts_v1: declarations and descriptors for
 * a host that links it. The two sources themselves include only the kit's
 * headers, as the kit's preflight requires.
 */
#ifndef GAMMA_TX_204_H
#define GAMMA_TX_204_H

#include "gamma_tx_enc.h"

#define GAMMA_TX204_ID 204u
#define GAMMA_TX204_DOMAIN 1u
#define GAMMA_TX204_DEC_SCRATCH_BYTES 0u
#define GAMMA_TX204_ENC_SCRATCH_BYTES 16777216u /* two side streams of 8 MiB */

gamma_tx_status_t gamma_tx204_decode(const gamma_ro_span_t *main_in, const gamma_ro_span_t *side_in,
                                     uint8_t side_count, uint8_t mode, uint8_t *out,
                                     size_t expected, void *scratch, size_t scratch_cap,
                                     size_t *written);
gamma_tx_status_t gamma_tx204_encode(const gamma_ro_span_t *raw, gamma_rw_span_t *main_out,
                                     gamma_rw_span_t *side_out, uint8_t *count, uint8_t *mode,
                                     void *scratch, size_t scratch_cap);

#define GAMMA_TX204_DEC \
    { GAMMA_TX204_ID, GAMMA_TX204_DOMAIN, GAMMA_TX204_DEC_SCRATCH_BYTES, gamma_tx204_decode }
#define GAMMA_TX204_ENC { GAMMA_TX204_DEC, GAMMA_TX204_ENC_SCRATCH_BYTES, gamma_tx204_encode }

#endif /* GAMMA_TX_204_H */
