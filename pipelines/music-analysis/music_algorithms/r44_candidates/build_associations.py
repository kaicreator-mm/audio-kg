"""Build the frozen, read-only association manifest for the 228 candidates.
No algorithm invocation, dynamic imports, network or execution admission.
"""
import ast, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
# Ordered with the batch-18 catalog. These are explicit human-selected source-local
# test methods and evidence sections, not inferred quality rankings.
ROWS = '''p01.spectral_pitch_shift|test_pitch.py|test_signed_pitch|pitch,negative,benchmark
p01.hilbert_expression|test_pitch.py|test_signed_expression|expression,negative,benchmark
p02.cepstral_envelope|test_algorithms.py|test_formant_direction|formant
p03.phase_vocoder|test_algorithms.py|test_stretch_pitch_length|stretch,impulse_negative,benchmark
p04.linear_phase_fir_eq|test_r44_fir_eq.py|test_peaking_gain_cut_and_boost|cases,max_center_error_db,max_response_error_db,iir_magnitude_delta_db,narrow_case
p04.sliding_peak_compressor|test_r44_peak_compressor.py|test_static_hard_knee|burst,steady_sine,perf,limitations
p04.spectral_dynamic_eq|test_spectral_dynamic_eq.py|test_gain_law|steady,burst,timing_s,max_pcm_delta
p03.anchored_phase_vocoder|test_anchored_pv.py|test_exact_cores|rows,mixed,negative
p04.multiband_rms|test_multiband.py|test_selective|paired,crossover_400hz_db,burst_pre_onset_peak,timing_median_seconds
p01.context_note_correction|test_context_notes.py|test_render_exact_geometry_and_no_mutation|cases,ten_second_median_seconds
p02.reference_harmonic_timbre|test_reference_timbre.py|test_restore_same_f0|rows,extreme,mixed,median_seconds
p04.relative_energy_deess|test_relative_deess.py|test_target_and_protected|rows,negative,onset,ten_second_wall_median_s
p04.explicit_span_deplosive|test_local_deplosive.py|test_target|rows,false_annotation_bass_db,benchmark
p04.explicit_breath_target|test_breath_target.py|test_target|rows,wrong_span_tone_db,median_10s_seconds
p04.block_truepeak|test_block_truepeak.py|test_inter_sample|rows,negative,benchmark
p01.observed_key_correction|test_observed_notes.py|test_correction|rows,missing_fundamental_nominal_hz,observed_hz,noise_abstain
p02.reference_lpc_transfer|test_lpc_transfer.py|test_improvement|rows,mixed_already_matched_second_after,ten_second_median_s,preopt_median_s
p03.anchored_wsola|test_anchored_wsola.py|test_anchor|rows,seam_step_max,source_step_max,ten_second_wsola_median_s,ten_second_pv_median_s
p05.plateau_evidence|test_repair.py|test_detection_exact|rows/plateau,negative/flat_constant_hits,timing_median_s/detect_10s
p05.reference_wiener|test_repair.py|test_wiener_improvement|rows/wiener,negative/contaminated_reference_clean_mse,timing_median_s/wiener_10s
p05.projected_declip|test_repair.py|test_declip|rows/declip,negative/heavy_clipping_status,timing_median_s/declip_1s
p05.bidirectional_ar_declick|test_repair.py|test_ar|rows/ar,negative/ar_noise_status,timing_median_s/ar_10s_one_span
p05.local_spectral_inpaint|test_repair.py|test_spectral|rows/spectral,negative/wrong_spectral_mask_clean_mse,optimization
p05.click_innovations|test_alternatives.py|test_click_exact|rows/detect,negative/intentional_impulse_hits
p05.noise_profile_gate|test_alternatives.py|test_gate_pairs|rows/gate,negative/contaminated_noise_span_mse
p05.local_quadratic_declip|test_alternatives.py|test_declip_pairs_and_protection|rows/declip,negative/heavy_clip_status,optimization
p05.hermite_declick|test_alternatives.py|test_hermite_pairs|rows/declick,negative/wrong_clean_span_local_mse
p05.ar_spectral_inpaint|test_alternatives.py|test_ar_pairs_and_protection|rows/spectral,negative/ar_noise_status
p01.harmonic_expression|test_diverse.py|test_harmonics|expression
p02.lpc_formant_warp|test_diverse.py|test_lpc_harmonic|lpc
p03.locked_phase_vocoder|test_diverse.py|test_pv_length|pv,pv_impulse,nearest_kernel
p04.minimum_phase_eq|test_diverse.py|test_minimum_phase_gain|minphase,minphase_impulse
p04.causal_dynamic_eq|test_diverse.py|test_dynamic_target|dynamic
p01.periodic_granular_pitch|test_events.py|test_pitch|pitch,optimization
p04.noise_deess|test_events.py|test_deess_burst|events
p04.transient_low_cut|test_events.py|test_low_burst|events,negative_bass_cut_db
p04.noise_breath_control|test_events.py|test_breath|events,negative_noise_instrument_cut_db
p04.feedback_compress|test_events.py|test_feedback|compress,feedback_initial_5ms_peak
p01.harmonic_fit_pitch|test_composition.py|test_harmonic_pitch|harmonic_pitch,harmonic_am
p02.aligned_local_timbre|test_composition.py|test_timbre|aligned_timbre
p03.redistribute_exact_silence|test_composition.py|test_silence_geometry|silence,splice_benchmark
p04.uniform_peak_headroom|test_composition.py|test_peak|uniform_peak
p05.decision_directed_wiener|test_composition.py|test_wiener|decision_wiener
p01.explicit_contour_correct|test_alignment.py|test_contour|contour,contour_negative
p02.reference_spectral_tilt|test_alignment.py|test_tilt|tilt,tilt_negative
p03.fractional_delay|test_alignment.py|test_delay_fractional|delay,delay_negative,optimization
p04.highpass_sidechain_compress|test_alignment.py|test_compress_high|compress,compress_negative
p05.harmonic_hum_projection|test_alignment.py|test_hum|hum,hum_negative
p01.harmonic_sieve|test_conditioning.py|test_missing_f0|pitch,pitch_even_only_negative
p03.gcc_phat_align|test_conditioning.py|test_lags|alignment
p04.gated_rms|test_conditioning.py|test_gated|normalization,composition
p05.dc_block|test_conditioning.py|test_dc|dc,dc_low_negative_db,composition
p05.dropout_runs|test_conditioning.py|test_dropout|zero_runs,transition_kernel
p01.nsdf_pitch_track|test_utilities.py|test_pitch|pitch,octave_negative
p03.positive_spectral_flux|test_utilities.py|test_onset|onsets,flux_optimization
p04.downward_rms_expander|test_utilities.py|test_expand|expander
p04.mid_side_width|test_utilities.py|test_width|width
p05.explicit_multisine_gap|test_utilities.py|test_gap|gap,gap_hidden_negative_rmse
p01.note_run_proposals|test_workflow.py|test_notes|notes,negative/note_octave_label
p02.reference_octave_shape|test_workflow.py|test_band|band_match,negative/wrong_band_same_source_rmse
p03.explicit_varispeed_map|test_workflow.py|test_map|varispeed,negative/map_changes_pitch
p04.dual_rms_transient_shape|test_workflow.py|test_transient|transient,negative/wanted_attack_cut_db,composition
p05.reference_spectral_subtraction|test_workflow.py|test_subtraction|subtraction,negative/contaminated_noise_rmse,profile_optimization,composition
p01.octave_continuity_path|test_editing.py|test_octave|octave,negative/true_short_octave_missed_frames,optimization
p03.crossfade_remove|test_editing.py|test_crossfade|crossfade,negative/antiphase_mid_abs,composition
p04.stereo_balance|test_editing.py|test_balance|balance,negative/intentional_pan_cut_db
p04.oversampled_soft_saturation|test_editing.py|test_saturation|saturation
p05.known_narrowband_notch|test_editing.py|test_notch|notch,negative/same_frequency_wanted_cut_db,composition
p01.inverse_explicit_tremolo|test_render_support.py|test_tremolo|tremolo,negative/wrong_tremolo_rmse,composition
p02.smoothed_reference_eq|test_render_support.py|test_reference|reference,negative/wrong_reference_shape_error_db
p03.correlation_crossfade|test_render_support.py|test_join|join,negative/antiphase_status
p04.linked_lookahead_sample_limit|test_render_support.py|test_limiter|limiter,negative/preceding_gain,optimization
p05.calibrated_piecewise_baseline|test_render_support.py|test_baseline|baseline,negative/wanted_baseline_rmse,composition
p01.vibrato_track_observe|test_adaptive.py|test_vibrato|vibrato,negative/unrelated_waveform_track_accepted
p03.clock_drift_resample|test_adaptive.py|test_drift|drift,negative/one_ppm_status,composition
p04.bass_stereo_width|test_adaptive.py|test_width|width,negative/desired_bass_side_cut_db
p04.hysteresis_gate|test_adaptive.py|test_gate|gate,negative/wanted_quiet_cut_db,optimization
p05.haar_reference_shrink|test_adaptive.py|test_wavelet|wavelet,negative/contaminated_reference_rmse,composition
p02.cepstral_reference_match|test_mix.py|test_cepstral|cepstral,negative/wrong_reference_shape_error
p03.phase_slope_align|test_mix.py|test_alignment|alignment,negative/unrelated_alignment
p04.parallel_rms_compress|test_mix.py|test_parallel|parallel,composition
p04.upward_rms_compress|test_mix.py|test_upward|upward,negative/noise_boost_db
p05.local_hum_projection|test_mix.py|test_hum|hum,negative/wanted_same_frequency_cut_db,performance,composition
p01.robust_pitch_drift|test_context.py|test_drift|drift,negative/unrelated_track_slope
p03.banded_feature_dtw|test_context.py|test_dtw|dtw,negative/unrelated_features,optimization
p04.explicit_gain_automation|test_context.py|test_gain|gain,negative/gain_overflow,composition
p05.repeated_donor_gap|test_context.py|test_gap|gap,negative/hidden_content_rmse,composition
p05.lower_quantile_denoise|test_context.py|test_noise|denoise,negative/continuous_tone_cut_db
p01.cepstral_f0_observe|test_spatial.py|test_cepstrum|cepstrum,negative/missing_odd_partials,negative/cepstrum_sparse
p02.explicit_harmonic_gain|test_spatial.py|test_harmonic_gain|harmonic,negative/unstable_harmonic
p03.causal_allpass_delay|test_spatial.py|test_allpass|allpass
p03.rms_envelope_lag|test_spatial.py|test_envelope|envelope,negative/flat_envelope
p04.equal_power_pan|test_spatial.py|test_pan|pan,negative/center_mono_sum_gain_db
p04.explicit_polarity_invert|test_spatial.py|test_polarity|polarity,negative/wrong_polarity_mono_rms
p04.complementary_shelf|test_spatial.py|test_shelf|shelf
p04.mid_side_block_compress|test_spatial.py|test_ms|ms,optimization,composition
p05.stereo_covariance_denoise|test_spatial.py|test_covariance|covariance,negative/contaminated_reference_output_rms,composition
p05.explicit_median_click|test_spatial.py|test_median|median,negative/median_high_frequency_refusal,negative/wrong_mask_change
p01.am_observe|test_practical.py|test_am|am,negative/am_unmodulated
p02.harmonic_residual_balance|test_practical.py|test_harmonics|harmonics,negative/harmonic_leakage_rmse
p03.block_energy_onsets|test_practical.py|test_onset|onsets,negative/wanted_level_change_proposal
p03.tempo_periodicity|test_practical.py|test_tempo|tempo,negative/flat_novelty
p04.external_sidechain_duck|test_practical.py|test_duck|duck,negative/duck_wrong_reference_cut_db,composition
p04.delayed_stereo_crossfeed|test_practical.py|test_crossfeed|crossfeed,negative/mono_comb_notch_rms
p04.local_rms_gain_rider|test_practical.py|test_rider|rider,negative/wanted_quiet_gain_db,optimization
p05.cycle_spun_haar|test_practical.py|test_wavelet|wavelet,negative/wavelet_contaminated_ref_rmse
p05.damped_ring_remove|test_practical.py|test_ring|ring,negative/wanted_ring_loss_rmse,composition
p05.temporal_median_spectral|test_practical.py|test_median|median,negative/wanted_transient_rmse
p01.harmonic_product_f0|test_extended.py|test_hps|rows/hps,negative/hps_sparse
p01.partial_phase_frequency|test_extended.py|test_phase|rows/phase,negative/phase_wrong_partial
p01.explicit_epoch_resynthesis|test_extended.py|test_epochs|rows/epochs,negative/epoch_wrong_marks_rmse
p02.lpc_pole_observe|test_extended.py|test_lpc|rows/lpc,negative/lpc_tone_poles
p02.erb_band_observe|test_extended.py|test_erb|rows/erb,negative/erb_below_band_power
p02.minimum_phase_reference|test_extended.py|test_reference|rows/reference,negative/reference_wrong_shape_rmse
p03.zero_crossing_splice|test_extended.py|test_splice|rows/splice,negative/splice_constant
p03.normalized_overlap_lag|test_extended.py|test_lag|rows/lag,negative/lag_periodic
p03.fixed_ola_stretch|test_extended.py|test_ola|rows/ola,negative/ola_tone_220_amp
p03.cubic_fractional_delay|test_extended.py|test_delay|rows/delay,negative/delay_high_frequency_gain_db
p04.linkwitz_riley_equalize|test_extended.py|test_crossover|rows/crossover,negative/crossover_unity_waveform_rmse
p04.multiband_sidechain_duck|test_extended.py|test_duck|rows/duck,negative/duck_wrong_reference_high_db
p04.hold_release_gate|test_extended.py|test_gate|rows/gate,negative/gate_wanted_quiet_db
p04.rms_lookahead_compress|test_extended.py|test_compress|rows/compress,negative/compress_pre_onset_db
p04.stereo_allpass_decorrelate|test_extended.py|test_allpass|rows/allpass,negative/allpass_downmix_6k_db
p04.frequency_selective_balance|test_extended.py|test_balance|rows/balance,negative/balance_intentional_low_right_db
p05.hampel_evidence|test_extended.py|test_hampel|rows/hampel,negative/hampel_intended_impulse_detected,optimization
p05.sparse_dct_gap|test_extended.py|test_dct|rows/dct,negative/dct_hidden_content_rmse,composition
p05.frequency_median_suppress|test_extended.py|test_median_mixture|rows/median,negative/median_wanted_tone_db
p05.local_polynomial_smooth|test_extended.py|test_smooth|rows/smooth,negative/smooth_wanted_high_db,composition
p01.amdf_pitch|test_mature.py|test_amdf|rows/amdf_pitch,negative/amdf_pitch
p01.ffmpeg_pitch|test_mature.py|test_pitch|rows/ffmpeg_pitch,negative/ffmpeg_pitch
p02.spectral_shape|test_mature.py|test_shape|rows/spectral_shape,negative/spectral_shape
p02.preemphasis|test_mature.py|test_preemphasis|rows/preemphasis,negative/preemphasis
p02.periodicity_hnr|test_mature.py|test_hnr|rows/periodicity_hnr,negative/periodicity_hnr
p03.ffmpeg_tempo|test_mature.py|test_tempo|rows/ffmpeg_tempo,negative/ffmpeg_tempo
p03.complex_onset|test_mature.py|test_complex|rows/complex_onset,negative/complex_onset
p03.insert_pause|test_mature.py|test_pause|rows/insert_pause,negative/insert_pause
p03.beat_phase|test_mature.py|test_beat|rows/beat_phase,negative/beat_phase
p04.biquad_peaking|test_mature.py|test_biquad|rows/biquad_peaking,negative/biquad_peaking,rows/composition
p04.butter_pass|test_mature.py|test_butter|rows/butter_pass,negative/butter_pass
p04.sample_envelope_compress|test_mature.py|test_compress|rows/sample_envelope_compress,negative/sample_envelope_compress
p04.slew_gain|test_mature.py|test_slew|rows/slew_gain,negative/slew_gain,benchmark
p04.stereo_correlation|test_mature.py|test_stereo|rows/stereo_correlation,negative/stereo_correlation
p04.crest_observe|test_mature.py|test_crest|rows/crest_observe,negative/crest_observe
p05.nlms_cancel|test_mature.py|test_nlms|rows/nlms_cancel,negative/nlms_cancel
p05.calibrated_fir_cancel|test_mature.py|test_calibrated|rows/calibrated_fir_cancel,negative/calibrated_fir_cancel,rows/composition
p05.hankel_gap|test_mature.py|test_hankel|rows/hankel_gap,negative/hankel_gap
p05.kalman_smooth|test_mature.py|test_kalman|rows/kalman_smooth,negative/kalman_smooth
p05.shoulder_hermite_declip|test_mature.py|test_declip|rows/shoulder_hermite_declip,negative/shoulder_hermite_declip
p01.rubberband_pitch|test_library.py|test_rubberband_pitch|rows/rubberband_pitch,negative/rubberband_pitch
p03.rubberband_tempo|test_library.py|test_rubberband_tempo|rows/rubberband_tempo,negative/rubberband_tempo
p05.fft_noise_reduce|test_library.py|test_fft_noise|rows/fft_noise_reduce,negative/fft_noise_reduce
p05.wavelet_noise_reduce|test_library.py|test_wavelet|rows/wavelet_noise_reduce,negative/wavelet_noise_reduce
p05.nonlocal_noise_reduce|test_library.py|test_nonlocal|rows/nonlocal_noise_reduce,negative/nonlocal_noise_reduce
p05.ffmpeg_declick|test_library.py|test_declick|rows/ffmpeg_declick,negative/ffmpeg_declick
p05.ffmpeg_declip|test_library.py|test_declip|rows/ffmpeg_declip,negative/ffmpeg_declip
p04.ffmpeg_sample_limit|test_library.py|test_limiter|rows/ffmpeg_sample_limit,negative/ffmpeg_sample_limit,composition
p04.ffmpeg_deess|test_library.py|test_deess|rows/ffmpeg_deess,negative/ffmpeg_deess
p04.ffmpeg_tilt|test_library.py|test_tilt|rows/ffmpeg_tilt,negative/ffmpeg_tilt
p02.pole_bandwidth|test_library.py|test_pole|rows/pole_bandwidth,negative/pole_bandwidth
p02.spectral_flatness|test_library.py|test_flatness|rows/spectral_flatness,negative/spectral_flatness
p02.subband_contrast|test_library.py|test_contrast|rows/subband_contrast,negative/subband_contrast
p03.beat_path|test_library.py|test_beat|rows/beat_path,negative/beat_path
p03.whitened_flux|test_library.py|test_whitened|rows/whitened_flux,negative/whitened_flux,optimization
p04.stereo_rotate|test_library.py|test_rotate|rows/stereo_rotate,negative/stereo_rotate
p04.interpolated_peak|test_library.py|test_peak|rows/interpolated_peak,negative/interpolated_peak
p04.band_expander|test_library.py|test_expander|rows/band_expander,negative/band_expander
p05.reference_coherence|test_library.py|test_coherence|rows/reference_coherence,negative/reference_coherence
p05.pchip_gap|test_library.py|test_pchip|rows/pchip_gap,negative/pchip_gap,composition
p01.voicing_hysteresis|test_focused.py|test_voicing_hysteresis|rows/voicing_hysteresis,negative/voicing_hysteresis
p01.note_drift_target|test_focused.py|test_note_drift_target|rows/note_drift_target,negative/note_drift_target
p01.chirp_correct|test_focused.py|test_chirp_correct|rows/chirp_correct,negative/chirp_correct,additional_paired,composition
p01.epoch_check|test_focused.py|test_epoch_check|rows/epoch_check,negative/epoch_check
p02.lpc_residual_recolor|test_focused.py|test_lpc_residual_recolor|rows/lpc_residual_recolor,negative/lpc_residual_recolor
p02.harmonic_filter_compensation|test_focused.py|test_harmonic_filter_compensation|rows/harmonic_filter_compensation,negative/harmonic_filter_compensation
p02.varying_ar_recolor|test_focused.py|test_varying_ar_recolor|rows/varying_ar_recolor,negative/varying_ar_recolor
p02.cepstral_distance_track|test_focused.py|test_cepstral_distance_track|rows/cepstral_distance_track,negative/cepstral_distance_track
p03.transient_move|test_focused.py|test_transient_move|rows/transient_move,negative/transient_move
p03.lag_join|test_focused.py|test_lag_join|rows/lag_join,negative/lag_join,optimization
p03.transient_reset_pv|test_focused.py|test_transient_reset_pv|rows/transient_reset_pv,negative/transient_reset_pv,composition/reset_pulse_witness
p03.monotone_anchor_map|test_focused.py|test_monotone_anchor_map|rows/monotone_anchor_map,negative/monotone_anchor_map
p05.compound_defect_evidence|test_focused.py|test_compound_defect_evidence|rows/compound_defect_evidence,negative/compound_defect_evidence
p05.matrix_pencil_gap|test_focused.py|test_matrix_pencil_gap|rows/matrix_pencil_gap,negative/matrix_pencil_gap,additional_paired,composition
p05.protected_spectral_subtract|test_focused.py|test_protected_spectral_subtract|rows/protected_spectral_subtract,negative/protected_spectral_subtract
p05.robust_poly_gap|test_focused.py|test_robust_poly_gap|rows/robust_poly_gap,negative/robust_poly_gap
p04.regularized_band_match|test_focused.py|test_regularized_band_match|rows/regularized_band_match,negative/regularized_band_match
p04.crest_target|test_focused.py|test_crest_target|rows/crest_target,negative/crest_target
p04.weighted_span_level|test_focused.py|test_weighted_span_level|rows/weighted_span_level,negative/weighted_span_level
p04.paired_fir_transfer|test_focused.py|test_paired_fir_transfer|rows/paired_fir_transfer,negative/paired_fir_transfer,additional_paired,composition
p05.rail_asymmetry|test_adaptive_repair.py|test_rail_asymmetry|rows/rail_asymmetry,negative/rail_asymmetry
p05.stereo_glitch_coincidence|test_adaptive_repair.py|test_stereo_glitch_coincidence|rows/stereo_glitch_coincidence,negative/stereo_glitch_coincidence
p05.bandlimited_gap|test_adaptive_repair.py|test_bandlimited_gap|rows/bandlimited_gap,negative/bandlimited_gap
p05.harmonic_am_gap|test_adaptive_repair.py|test_harmonic_am_gap|rows/harmonic_am_gap,negative/harmonic_am_gap,composition,negative/hidden_harmonic_gap_event
p05.stft_phase_bridge|test_adaptive_repair.py|test_stft_phase_bridge|rows/stft_phase_bridge,negative/stft_phase_bridge
p05.template_click_remove|test_adaptive_repair.py|test_template_click_remove|rows/template_click_remove,negative/template_click_remove
p05.robust_baseline|test_adaptive_repair.py|test_robust_baseline|rows/robust_baseline,negative/robust_baseline
p05.tracked_narrowband|test_adaptive_repair.py|test_tracked_narrowband|rows/tracked_narrowband,negative/tracked_narrowband
p05.sure_dct_denoise|test_adaptive_repair.py|test_sure_dct_denoise|rows/sure_dct_denoise,negative/sure_dct_denoise
p05.inverse_softclip|test_adaptive_repair.py|test_inverse_softclip|rows/inverse_softclip,negative/inverse_softclip,composition
p04.peak_constrained_level|test_adaptive_repair.py|test_peak_constrained_level|rows/peak_constrained_level,negative/peak_constrained_level
p04.smooth_gain_fit|test_adaptive_repair.py|test_smooth_gain_fit|rows/smooth_gain_fit,negative/smooth_gain_fit,optimization
p04.calibrated_transfer|test_adaptive_repair.py|test_calibrated_transfer|rows/calibrated_transfer,negative/calibrated_transfer
p04.fit_peaking_eq|test_adaptive_repair.py|test_fit_peaking_eq|rows/fit_peaking_eq,negative/fit_peaking_eq
p04.calibrated_gate_threshold|test_adaptive_repair.py|test_calibrated_gate_threshold|rows/calibrated_gate_threshold,negative/calibrated_gate_threshold
p04.attack_time_fit|test_adaptive_repair.py|test_attack_time_fit|rows/attack_time_fit,negative/attack_time_fit
p04.validated_mix|test_adaptive_repair.py|test_validated_mix|rows/validated_mix,negative/validated_mix
p04.protected_level|test_adaptive_repair.py|test_protected_level|rows/protected_level,negative/protected_level,negative/protected_level_boundary
p04.quantile_dynamics_match|test_adaptive_repair.py|test_quantile_dynamics_match|rows/quantile_dynamics_match,negative/quantile_dynamics_match
p04.compressor_curve_fit|test_adaptive_repair.py|test_compressor_curve_fit|rows/compressor_curve_fit,negative/compressor_curve_fit
p04.convolution_room|test_production.py|test_convolution_room|rows/convolution_room,negative/convolution_room,additional_paired/convolution,optimization,composition
p04.schroeder_room|test_production.py|test_schroeder_room|rows/schroeder_room,negative/schroeder_room
p04.fdn_room|test_production.py|test_fdn_room|rows/fdn_room,negative/fdn_room
p04.chorus|test_production.py|test_chorus|rows/chorus,negative/chorus
p04.flanger|test_production.py|test_flanger|rows/flanger,negative/flanger
p04.phaser|test_production.py|test_phaser|rows/phaser,negative/phaser
p04.pingpong_delay|test_production.py|test_pingpong_delay|rows/pingpong_delay,negative/pingpong_delay
p04.ducked_multitap_echo|test_production.py|test_ducked_multitap_echo|rows/ducked_multitap_echo,negative/ducked_multitap_echo
p04.frequency_shift|test_production.py|test_frequency_shift|rows/frequency_shift,negative/frequency_shift
p04.ring_mod|test_production.py|test_ring_mod|rows/ring_mod,negative/ring_mod
p04.harmonic_exciter|test_production.py|test_harmonic_exciter|rows/harmonic_exciter,negative/harmonic_exciter
p04.asymmetric_waveshape|test_production.py|test_asymmetric_waveshape|rows/asymmetric_waveshape,negative/asymmetric_waveshape
p04.midside_eq|test_production.py|test_midside_eq|rows/midside_eq,negative/midside_eq
p04.phase_peak_reduce|test_production.py|test_phase_peak_reduce|rows/phase_peak_reduce,negative/phase_peak_reduce
p04.resonance_suppress|test_production.py|test_resonance_suppress|rows/resonance_suppress,negative/resonance_suppress
p04.tpdf_dither|test_production.py|test_tpdf_dither|rows/tpdf_dither,negative/tpdf_dither,additional_paired/dither,composition
p04.shaped_dither|test_production.py|test_shaped_dither|rows/shaped_dither,negative/shaped_dither,additional_paired/dither
p04.loudnorm_two_pass|test_production.py|test_loudnorm_two_pass|rows/loudnorm_two_pass,negative/loudnorm_two_pass,additional_paired/loudnorm
p04.spectral_transient_shape|test_production.py|test_spectral_transient_shape|rows/spectral_transient_shape,negative/spectral_transient_shape
p04.oversampled_domain_limit|test_production.py|test_oversampled_domain_limit|rows/oversampled_domain_limit,negative/oversampled_domain_limit,additional_paired/limiter,composition
p04.mix_gain_fit|test_mixcraft.py|test_mix_gain_fit|rows/mix_gain_fit,negative/mix_gain_fit,additional_paired/gain_fit
p04.priority_peak_mix|test_mixcraft.py|test_priority_peak_mix|rows/priority_peak_mix,negative/priority_peak_mix,additional_paired/peak_budget,composition,optimization
p04.priority_energy_mix|test_mixcraft.py|test_priority_energy_mix|rows/priority_energy_mix,negative/priority_energy_mix
p04.spectral_carve|test_mixcraft.py|test_spectral_carve|rows/spectral_carve,negative/spectral_carve,additional_paired/carve,composition
p04.stereo_correlation_guard|test_mixcraft.py|test_stereo_correlation_guard|rows/stereo_correlation_guard,negative/stereo_correlation_guard
p04.itd_ild_pan|test_mixcraft.py|test_itd_ild_pan|rows/itd_ild_pan,negative/itd_ild_pan
p04.band_pan|test_mixcraft.py|test_band_pan|rows/band_pan,negative/band_pan
p04.moving_pan|test_mixcraft.py|test_moving_pan|rows/moving_pan,negative/moving_pan
p04.principal_mono|test_mixcraft.py|test_principal_mono|rows/principal_mono,negative/principal_mono
p04.covariance_color|test_mixcraft.py|test_covariance_color|rows/covariance_color,negative/covariance_color,additional_paired/covariance
p04.stereo_matrix_room|test_mixcraft.py|test_stereo_matrix_room|rows/stereo_matrix_room,negative/stereo_matrix_room
p04.channel_vocoder|test_mixcraft.py|test_channel_vocoder|rows/channel_vocoder,negative/channel_vocoder
p04.subharmonic_layer|test_mixcraft.py|test_subharmonic_layer|rows/subharmonic_layer,negative/subharmonic_layer
p04.granular_texture|test_mixcraft.py|test_granular_texture|rows/granular_texture,negative/granular_texture
p04.phase_diffuse|test_mixcraft.py|test_phase_diffuse|rows/phase_diffuse,negative/phase_diffuse
p04.spectral_freeze|test_mixcraft.py|test_spectral_freeze|rows/spectral_freeze,negative/spectral_freeze
p01.harmonic_chroma|test_mixcraft.py|test_harmonic_chroma|rows/harmonic_chroma,negative/harmonic_chroma
p01.tuning_offset|test_mixcraft.py|test_tuning_offset|rows/tuning_offset,negative/tuning_offset
p01.chord_template|test_mixcraft.py|test_chord_template|rows/chord_template,negative/chord_template
p03.swing_targets|test_mixcraft.py|test_swing_targets|rows/swing_targets,negative/swing_targets'''
POLICY={
'audio.mix.gain':('Joint gains only for explicit aligned stem and reference geometry; require identifiable fit and holdout.','Verify rights/reference provenance; use actual output and peak checks; refuse mismatch.'),
'audio.mix.priority':('Allocate accompaniment gain under a specified sample-peak or mixed-power budget while retaining explicit foreground.','Block discontinuities and constraints differ; remeasure after downstream changes, no natural mix claim.'),
'audio.mix.masking':('Explicit key-driven time-frequency intentional mix attenuation; not blind source isolation.','Before priority allocation and final peak; verify reference intent and nonoverlap loss.'),
'audio.stereo.downmix':('Covariance principal mono projection only with explicit mono output intent.','Quiet independent sources may disappear; verify compatibility and output channel change.'),
'audio.stereo.color':('Match explicit stereo covariance, bounded SPD transform, not identity.','Verify reference and phase/peak intent; covariance equality alone not quality.'),
'audio.space.texture':('Creative grain/phase/freeze synthesis, not natural restoration.','Preserve dry asset, inspect generated content and tail/peak before final level.'),
'music.harmony.observe':('Advisory pitch-class or triad hypotheses; explicit evidence and ambiguity.','Before independent context reasoning; do not automatically correct or promote music truth.'),
'vocal.space.reverb':('Creative room rendering only, explicit IR or stable algorithmic delays.','Before final dynamics; retain input and document tail crop and gain. Never treat as dereverb.'),
'audio.space.modulation':('Explicit creative modulation, not natural expression correction.','Before final level/peak; check altered time, pitch and mono intent.'),
'audio.space.delay':('Intentional echo, explicit delay/feedback or dry-driven wet attenuation; static taps alone overlap convolution.','Check crop, mono intent, peak; do not inherit dry timing.'),
'vocal.harmonics.saturate':('Intentional harmonic coloring, not restoration.','Before final peak; assess alias, level and wanted timbre.'),
'audio.space.midside':('Independent mid/side spectral shaping; stereo only.','Measure mid/side and mono compatibility after processing.'),
'audio.quantize.dither':('Final-stage signed-grid quantization, noise added.','Do after all audio gain/processing; remeasure final peak and do not repeat dither.'),
'audio.level.loudness':('Measured two-pass loudness target under explicit peak constraint.','Before final representation; if target unmet abstain; no standards certification.'),
'vocal.eq.reference':('Explicit matched-target linear transfer or band fitting, not source identity.','Before final peak check; require independently supported reference, holdout where applicable, and monitor ringing.'),
'audio.stereo.rotate':('Explicit orthogonal stereo rotation, not panning or width scaling.','Before final peak check; validate mono sum and spatial intent.'),
'vocal.timbre.color':('Explicit coloration, not reference restoration or formant control.','Before final peak check, compare desired tonal balance and edge state.'),
'audio.stereo.observe':('Read-only interchannel measurements, not stereo intent.','Before independently supported stereo edits; inspect downmix and channel energy.'),
'audio.level.observe':('Read-only sample peak/RMS measures, not calibrated loudness or true peak.','Before independently supported gain edits; check final representation separately.'),
'vocal.timbre.observe':('Read-only spectral energy and all-pole observations; not phonetic or timbre truth.','Before independently supported timbre edits; preserve source, observation limits and reference context.'),
'vocal.expression.observe':('Read-only explicit-rate amplitude observation; not general expression truth.','Before any independently supported expression edit; retain carrier and rate uncertainty.'),
'audio.stereo.crossfeed':('Explicit delayed opposite-channel mixture, not HRTF.','Before stereo dynamics, verify mono comb cancellation, edge loss and peak.'),
'vocal.timbre.harmonic_gain':('Caller-selected stationary harmonics and gains only; no automatic timbre inference.','After verified F0; compare harmonic magnitudes and residual, protect changing content.'),
'audio.stereo.pan':('Explicit equal-power mono panning; no inferred placement.','Before stereo dynamics; recheck geometry, downmix and peak.'),
'audio.stereo.polarity':('Explicit selected channel sign flip; not polarity detection.','Before stereo covariance or downmix; verify source intent and mono compatibility.'),
'audio.eq.shelf':('Asymptotic shelf magnitude target; causal phase response, not peaking EQ.','Before final peak check; measure frequency response and edge state.'),
'audio.level.automation':('Explicit gain knots only; not loudness or limiting.','After coordinate remapping; recheck output range and final peak.'),
'vocal.expression.level':('Explicit known amplitude modulation law only; not pitch or inferred expression.','Before gain processing; compare intended envelope and recheck output peak.'),
'audio.limit.samplepeak':('Linked sample peak ceiling only, not true peak.','Near final output; independently measure representation and intersample peak, preserve transient intent.'),
'audio.stereo.balance':('Explicit whole-span RMS balance only; intentional pan may be harmed.','Before final peak check; protect stereo intent and verify channel levels.'),
'vocal.dynamics.saturate':('Intentional nonlinear coloration; compare same-law oversampling on identical input.','Before final peak check; inspect gain, aliasing and wanted timbre, not a limiter.'),
'vocal.dynamics.transient':('Fast/slow envelope contrast; not an onset classifier.','Before final peak check; measure wanted attacks and steady ripple, protect existing anchors.'),
'vocal.pitch.shift':('Stationary pitch adjustment; select one renderer for a given edit.','After trusted F0 when required; remeasure pitch and duration before timbre or dynamics.'),
'vocal.pitch.correct':('Explicit note or pitch target; compare correction and bypass on identical support.','Before time-coordinate changes; reobserve pitch after edits; retain passing notes and low-confidence refusals.'),
'vocal.pitch.expression':('Controlled modulation with explicit stationary F0; not automatic vibrato removal.','After pitch correction only if intentional expression is still required; avoid double modulation.'),
'vocal.pitch.observe':('Read-only bounded pitch hypotheses; ambiguity is not a confirmed note.','Before pitch correction; human or independently supported target required, no automatic edit.'),
'vocal.formant.control':('Envelope adjustment with explicit F0/ratio, not individual formant truth.','After pitch edit if support still valid; measure pitch and relative shape separately.'),
'vocal.timbre.restore':('Reference-conditioned relative spectral shape; verify same intended source/phonetic context.','After alignment when needed; compare bypass and local spans; do not chain alternative restorers blindly.'),
'vocal.timing.edit':('Choose time-stretch, silence-edit or delay according to its actual geometry; they are not substitutes.','Before downstream sample-index edits, remap coordinates, record lost edge/inserted samples and remeasure.'),
'vocal.timing.transient':('Explicit anchors; choose one transient-aware route and retain seam hazards.','Before downstream span operations; consume returned output anchors, not original indices.'),
'vocal.eq.parametric':('Choose phase/latency tradeoff; compare same target magnitude not raw waveform only.','Before final peak check; assess pre/post ringing and output headroom.'),
'vocal.eq.dynamic':('Frequency-dependent gain; choose causal vs centered according to support constraints.','Before final peak check; inspect adjacent bands, recovery and unwanted gain.'),
'vocal.dynamics.compress':('Select detector/gain law according to target dynamics; not a limiter.','Before final independent peak check; inspect attack, release, quiet-neighbor and stereo behavior.'),
'vocal.dynamics.deess':('Acoustic high-frequency attenuation, not guaranteed sibilance labels.','After trusted event assessment; inspect protected harmonics and false positives; avoid double attenuation.'),
'vocal.deplosive':('Local low-frequency transient attenuation; protect desired bass and use supported event boundaries.','Before broadband dynamics; validate event support and outside samples.'),
'vocal.breath.control':('Explicit or acoustic-proxy breath control; not isolation or phonetic recognition.','Before broadband dynamics; compare local RMS, cap and protected voiced content.'),
'audio.limit.truepeak':('Finite-grid peak control only; scalar headroom and dynamic control differ.','Final amplitude-affecting stage; remeasure final representation; abstention is not a safe output.'),
'audio.level.normalize':('Gated RMS level target, not LUFS or limiter.','Before final peak check; report achieved level and caps, not requested level alone.'),
'audio.defect.detect':('Read-only evidence of candidate defects; intentional events can be indistinguishable.','Before independently authorized masks/repair; never convert observations into automatic repair.'),
'audio.denoise':('Match reference-noise, known-hum or DC problem to actual route; they are not interchangeable.','Before dynamics if supported; compare residual noise and desired content; verify reference provenance.'),
'audio.declip':('Known clipping geometry; refuse unsupported masks; compare same-input alternatives.','Before later gain/dynamics; preserve unmasked samples and retain heavy clipping refusals.'),
'audio.declick':('Explicit short gap with predictable context; retain original support coordinates.','Before timing edits; compare AR and interpolation only on comparable support; preserve outside samples.'),
'vocal.timing.observe':('Read-only acoustic flux proposals, not verified anchors.','Before independent event adjudication; never automatically edit from proposals.'),
'vocal.dynamics.expand':('Attenuate low-level audio intentionally; not noise isolation.','Before final dynamics/peak check; verify quiet wanted content and attack/release.'),
'audio.stereo.width':('Explicit mid-side geometry; stereo only.','Before final peak verification; inspect wanted side content, overflow and downmix.'),
'audio.spectral.repair':('Explicit bounded time-frequency rectangle and coherent context.','Before timing changes; freeze STFT geometry and compare local damage, not aggregate improvement only.')}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ref(p):return {'path':str(p.relative_to(ROOT)), 'sha256':digest(p)}
def resolve_pointer(data,p):
    for part in p.split('/'):data=data[part]
    return data
def build():
    catalog=json.loads((ROOT/'CAPABILITIES.json').read_text()); entries=catalog['candidates']; by={x['id']:x for x in entries}; rows=[]
    for line in ROWS.splitlines():
        ident,test,method,sections=line.split('|'); x=by[ident]; source=ROOT/x['source']; folder=source.parent; evidence=ROOT/x['evidence']; tree=ast.parse(source.read_text()); name=x['python_entrypoint'].split('.')[-1]; fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
        test_path=folder/test; tt=ast.parse(test_path.read_text()); cls=next(n for n in tt.body if isinstance(n,ast.ClassDef) and any(isinstance(m,ast.FunctionDef) and m.name==method for m in n.body)); alltests=[n.name for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]; direct=[n.name for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_') and any(isinstance(k,ast.Call) and ((isinstance(k.func,ast.Name) and k.func.id==name) or (isinstance(k.func,ast.Attribute) and k.func.attr==name)) for k in ast.walk(n))]; assert method in direct,(ident,method)
        # Include all same-folder test methods but distinguish direct calls from suite-only coverage.
        experience=folder/(evidence.name.replace('EVIDENCE.json','EXPERIENCE.md') if evidence.name.endswith('EVIDENCE.json') else 'EXPERIENCE.md'); assert experience.is_file()
        expname={'pitch.py':'experiment.py','context_notes.py':'benchmark_context.py','observed_notes.py':'benchmark_observed.py','algorithms.py':'experiment.py'}.get(source.name,'benchmark.py'); experiment=folder/expname; assert experiment.is_file()
        data=json.loads(evidence.read_text()); selectors=sections.split(','); [resolve_pointer(data,s) for s in selectors]
        dependencies=[]; external=set();
        for n in ast.walk(tree):
            modules=[n.module] if isinstance(n,ast.ImportFrom) else [a.name for a in n.names] if isinstance(n,ast.Import) else []
            for m in modules:
                if not m:continue
                base=m.split('.')[0]; local=folder/(base+'.py')
                if local.is_file() and local!=source:dependencies.append(ref(local))
                elif base in ('numpy','scipy'):external.add(base)
        # Some cross-folder dependencies are loaded by exact path rather than import.
        if ident=='p03.anchored_phase_vocoder':dependencies.append(ref(ROOT/'p02_p03/algorithms.py'))
        if ident=='p03.anchored_wsola':dependencies.extend(ref(ROOT/p) for p in ('p03_anchored_pv/anchored_pv.py','p02_p03/algorithms.py')) # benchmark comparison, not renderer dependency
        if ident in ('p01.context_note_correction','p01.observed_key_correction'):dependencies.extend(ref(folder/p) for p in ('pitch.py','p02_p03_reused.py'))
        if ident in ('p03.banded_feature_dtw','p04.mid_side_block_compress','p03.lag_join'):dependencies.append(ref(folder/'baseline_preopt.py'))
        if ident in ('p01.ffmpeg_pitch','p03.ffmpeg_tempo','p04.loudnorm_two_pass') or (x['folder']=='p01_p05_library' and name in ('rubberband_pitch','rubberband_tempo','fft_noise_reduce','wavelet_noise_reduce','nonlocal_noise_reduce','ffmpeg_declick','ffmpeg_declip','ffmpeg_sample_limit','ffmpeg_deess','ffmpeg_tilt')):dependencies.append(ref(folder/'FFMPEG-REPLAY.txt'))
        deps={d['path']:d for d in dependencies}; use,chain=POLICY[x['unit']]
        rows.append({'id':ident,'unit':x['unit'],'catalog_entry_sha256':hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'signature':name+'('+ast.unparse(fn.args)+')','source':ref(source),'input':x['input'],'parameter_bounds':x['parameter_bounds'],'output_geometry':x['output_geometry'],'test':{**ref(test_path),'class':cls.name,'representative':method,'direct_call_methods':direct,'suite_methods_not_direct':sorted(set(alltests)-set(direct)),'command':['python','-m','unittest','-v',test_path.stem+'.'+cls.name+'.'+method],'cwd':x['folder']},'experiment':{**ref(experiment),'scope':'shared experiment; do not attribute every measurement to this route'},'evidence':{**ref(evidence),'sections':selectors,'scope':'existing synthetic observations; shared sections may contain other routes; not a new experiment'},'experience':ref(experience),'local_dependency_or_comparator_files':list(deps.values()),'runtime_requirements':ref(ROOT/'requirements-replay.txt'),'numeric_imports':sorted(external),'usage':use,'composition_boundary':chain,'limitations':x['limitations'],'alternatives_same_unit':[y['id'] for y in entries if y['unit']==x['unit'] and y['id']!=ident],'historical_comparator':x['comparator'],'receipt':x['receipt'],'execution_authority':False,'quality':'NOT_ASSESSED'})
    assert len(rows)==len(by)==248 and {r['id'] for r in rows}==set(by)
    return {'format':'audio-kg-r44-associations/1','source_head':'17122e05bbd6bbb05a409efc518025373de9b5c7','scope':'248 offline candidates; read-only association metadata, no ACU registration','catalog':ref(ROOT/'CAPABILITIES.json'),'execution_authority':False,'candidates':rows}
if __name__=='__main__':print(json.dumps(build(),ensure_ascii=False,indent=2))
