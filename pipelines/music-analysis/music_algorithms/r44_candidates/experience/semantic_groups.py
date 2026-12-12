"""Curated operational roles for the frozen 168-candidate pool, not equivalence proofs.
Each line: unit | narrower use family | short candidate names. A pair in a shared
family is an alternative to compare, not a claim of substitutability.
"""
GROUPS = '''
audio.declick|explicit local reconstruction|bidirectional_ar_declick explicit_median_click hermite_declick pchip_gap
audio.declick|external detector repair|ffmpeg_declick
audio.declick|repeat donor|repeated_donor_gap
audio.declip|explicit plateau model|local_quadratic_declip projected_declip shoulder_hermite_declip
audio.declip|external detector repair|ffmpeg_declip
audio.defect.detect|sample anomaly evidence|click_innovations hampel_evidence
audio.defect.detect|run geometry evidence|dropout_runs plateau_evidence
audio.defect.detect|reference relationship evidence|reference_coherence
audio.denoise|reference transfer cancellation|calibrated_fir_cancel nlms_cancel
audio.denoise|baseline removal|calibrated_piecewise_baseline dc_block
audio.denoise|reference wavelet threshold|cycle_spun_haar haar_reference_shrink
audio.denoise|external wavelet threshold|wavelet_noise_reduce
audio.denoise|explicit local ringing model|damped_ring_remove
audio.denoise|reference spectral attenuation|decision_directed_wiener noise_profile_gate reference_spectral_subtraction reference_wiener
audio.denoise|external spectral attenuation|fft_noise_reduce
audio.denoise|internal noise estimation|lower_quantile_denoise
audio.denoise|frequency median suppression|frequency_median_suppress
audio.denoise|temporal median suppression|temporal_median_spectral
audio.denoise|known narrowband suppression|harmonic_hum_projection known_narrowband_notch local_hum_projection
audio.denoise|sample smoothing|kalman_smooth local_polynomial_smooth
audio.denoise|external similarity smoothing|nonlocal_noise_reduce
audio.denoise|stereo spatial reference suppression|stereo_covariance_denoise
audio.eq.shelf|spectral slope EQ|complementary_shelf ffmpeg_tilt
audio.level.automation|explicit control curve|explicit_gain_automation
audio.level.automation|control slope constraint|slew_gain
audio.level.normalize|global gain target|gated_rms
audio.level.normalize|local gain target|local_rms_gain_rider
audio.level.observe|crest proxy|crest_observe
audio.level.observe|interpolated peak proxy|interpolated_peak
audio.limit.samplepeak|sample peak ceiling|ffmpeg_sample_limit linked_lookahead_sample_limit
audio.limit.truepeak|local finite-grid constraint|block_truepeak
audio.limit.truepeak|global finite-grid constraint|uniform_peak_headroom
audio.spectral.repair|spectrotemporal inpaint|ar_spectral_inpaint local_spectral_inpaint
audio.spectral.repair|waveform model gap|explicit_multisine_gap hankel_gap sparse_dct_gap
audio.stereo.balance|band-specific balance|frequency_selective_balance
audio.stereo.balance|whole-band balance|stereo_balance
audio.stereo.width|side amplitude|bass_stereo_width mid_side_width
audio.stereo.width|phase decorrelation|stereo_allpass_decorrelate
vocal.breath.control|explicit span attenuation|explicit_breath_target noise_breath_control
vocal.deplosive|explicit span attenuation|explicit_span_deplosive transient_low_cut
vocal.dynamics.compress|caller sidechain duck|external_sidechain_duck
vocal.dynamics.compress|whole-band downward dynamics|feedback_compress highpass_sidechain_compress rms_lookahead_compress sample_envelope_compress sliding_peak_compressor
vocal.dynamics.compress|spatial dynamics|mid_side_block_compress
vocal.dynamics.compress|frequency-dependent dynamics|multiband_rms
vocal.dynamics.compress|parallel blend dynamics|parallel_rms_compress
vocal.dynamics.compress|upward dynamics|upward_rms_compress
vocal.dynamics.deess|high-band event attenuation|ffmpeg_deess noise_deess relative_energy_deess
vocal.dynamics.expand|band expansion|band_expander
vocal.dynamics.expand|whole-band expansion|downward_rms_expander
vocal.dynamics.expand|stateful gate|hold_release_gate hysteresis_gate
vocal.eq.dynamic|dynamic frequency attenuation|causal_dynamic_eq multiband_sidechain_duck spectral_dynamic_eq
vocal.eq.parametric|parametric peak response|biquad_peaking linear_phase_fir_eq minimum_phase_eq
vocal.eq.parametric|pass filter|butter_pass
vocal.eq.parametric|crossover balance|linkwitz_riley_equalize
vocal.formant.control|envelope warp|cepstral_envelope lpc_formant_warp
vocal.formant.control|explicit pole damping|pole_bandwidth
vocal.pitch.correct|inferred note target|context_note_correction observed_key_correction
vocal.pitch.correct|provided contour target|explicit_contour_correct
vocal.pitch.expression|phase/frequency modulation|harmonic_expression hilbert_expression
vocal.pitch.observe|waveform F0 candidates|amdf_pitch cepstral_f0_observe harmonic_product_f0 harmonic_sieve nsdf_pitch_track
vocal.pitch.observe|supplied F0 postprocess|note_run_proposals octave_continuity_path robust_pitch_drift vibrato_track_observe
vocal.pitch.observe|partial phase frequency|partial_phase_frequency
vocal.pitch.shift|pitch-synchronous synthesis|explicit_epoch_resynthesis periodic_granular_pitch
vocal.pitch.shift|spectral or harmonic render|harmonic_fit_pitch spectral_pitch_shift
vocal.pitch.shift|external pitch render|ffmpeg_pitch rubberband_pitch
vocal.timbre.harmonic_gain|individual harmonic gain|explicit_harmonic_gain
vocal.timbre.harmonic_gain|harmonic residual mixing|harmonic_residual_balance
vocal.timbre.observe|spectral band descriptors|erb_band_observe spectral_flatness spectral_shape subband_contrast
vocal.timbre.observe|source-filter pole descriptors|lpc_pole_observe
vocal.timbre.observe|periodicity descriptor|periodicity_hnr
vocal.timbre.restore|time-aligned transfer|aligned_local_timbre
vocal.timbre.restore|stationary spectral shape|cepstral_reference_match minimum_phase_reference reference_octave_shape reference_spectral_tilt smoothed_reference_eq
vocal.timbre.restore|harmonic shape transfer|reference_harmonic_timbre
vocal.timbre.restore|all-pole transfer|reference_lpc_transfer
vocal.timing.edit|fractional delay render|causal_allpass_delay cubic_fractional_delay fractional_delay
vocal.timing.edit|sample clock or speed change|clock_drift_resample explicit_varispeed_map
vocal.timing.edit|explicit splice|correlation_crossfade crossfade_remove insert_pause redistribute_exact_silence
vocal.timing.edit|external preserve-pitch stretch|ffmpeg_tempo rubberband_tempo
vocal.timing.edit|negative stretch baseline|fixed_ola_stretch
vocal.timing.edit|reference-based alignment|gcc_phat_align phase_slope_align
vocal.timing.edit|spectral stretch|locked_phase_vocoder phase_vocoder
vocal.timing.observe|nonlinear alignment path|banded_feature_dtw
vocal.timing.observe|supplied rhythmic features|beat_path beat_phase tempo_periodicity
vocal.timing.observe|event proposals|block_energy_onsets complex_onset positive_spectral_flux whitened_flux
vocal.timing.observe|lag proposals|normalized_overlap_lag rms_envelope_lag
vocal.timing.observe|splice proposals|zero_crossing_splice
vocal.timing.transient|anchored stretch|anchored_phase_vocoder anchored_wsola
'''

# Cross-unit review leads: overlapping intent is not a duplicate conclusion.
CROSS = [
 ('p04.mid_side_width','p04.delayed_stereo_crossfeed','Instant symmetric crossfeed is a retired equivalent under a parameter mapping; implemented delayed route is not that transfer.'),
 ('p04.spectral_dynamic_eq','p04.band_expander','Both frequency-selective dynamics, different control law and action.'),
 ('p04.external_sidechain_duck','p04.multiband_sidechain_duck','External sidechain attenuation with different spectral support.'),
 ('p05.pchip_gap','p05.hankel_gap','Explicit repair geometry overlap; local shape versus low rank model.'),
 ('p04.block_truepeak','p04.interpolated_peak','Finite-grid peak observer versus renderer, not substitutes.'),
 ('p03.gcc_phat_align','p03.normalized_overlap_lag','Reference lag-related purpose, observer/render and correlation weighting differ.'),
 ('p01.explicit_contour_correct','p01.spectral_pitch_shift','Contour-target editing versus fixed global pitch shift; only overlap on restricted target.'),
 ('p02.minimum_phase_reference','p04.minimum_phase_eq','Reference-derived response versus explicit EQ response.'),
 ('p05.known_narrowband_notch','p04.biquad_peaking','Frequency selective suppression overlap; distinct response and controls.'),
 ('p04.local_rms_gain_rider','p04.sample_envelope_compress','Both time-varying gain; target normalization versus compression law.'),
]
