-- SAP v1 canonical package index proposal. One database per sealed song build.
-- All rows populated in one transaction; complete and cross-table semantic
-- validation is additionally required. Existing producer DB is not replaced.
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;
CREATE TABLE package (
  singleton INTEGER PRIMARY KEY CHECK(singleton=1),
  format TEXT NOT NULL CHECK(format='audio-kg-song-asset/1'),
  content_sha256 TEXT NOT NULL CHECK(length(content_sha256)=64),
  source_bytes INTEGER NOT NULL CHECK(source_bytes>0),
  source_ref TEXT NOT NULL,
  decode_recipe_sha256 TEXT NOT NULL CHECK(length(decode_recipe_sha256)=64),
  build_id TEXT NOT NULL CHECK(length(build_id)=64),
  plan_sha256 TEXT NOT NULL CHECK(length(plan_sha256)=64),
  producer_head TEXT NOT NULL CHECK(length(producer_head)=40),
  producer_manifest_sha256 TEXT NOT NULL CHECK(length(producer_manifest_sha256)=64),
  profile_sha256 TEXT NOT NULL CHECK(length(profile_sha256)=64),
  status TEXT NOT NULL CHECK(status IN ('COMPLETE','PARTIAL')),
  sample_rate_hz INTEGER NOT NULL CHECK(sample_rate_hz>0),
  frame_count INTEGER NOT NULL CHECK(frame_count>0),
  source_channels INTEGER NOT NULL CHECK(source_channels>0),
  title TEXT, artist TEXT, language TEXT,
  summary_md TEXT NOT NULL,
  summary_json TEXT NOT NULL CHECK(json_valid(summary_json) AND json_type(summary_json)='object'),
  accepted_claims INTEGER NOT NULL DEFAULT 0 CHECK(accepted_claims=0)
);
CREATE TABLE rights (
  usage TEXT PRIMARY KEY CHECK(usage IN ('analysis','reference_generation','voice_use','training','publication','derivative_creation','external_processing')),
  status TEXT NOT NULL CHECK(status IN ('UNKNOWN','NOT_PERMITTED','PERMITTED')),
  receipt_sha256 TEXT,
  CHECK(status!='PERMITTED' OR (receipt_sha256 IS NOT NULL AND length(receipt_sha256)=64))
);
CREATE TABLE component (
  key TEXT PRIMARY KEY CHECK(key IN ('metadata','stems','acoustic','rhythm','harmony','melody','lyrics','timbre','expression','structure','arrangement','production','semantic','embeddings','intervals','evidence')),
  status TEXT NOT NULL CHECK(status IN ('AVAILABLE','PARTIAL','NOT_APPLICABLE','NOT_RUN','FAILED')),
  summary_md TEXT NOT NULL,
  summary_json TEXT NOT NULL CHECK(json_valid(summary_json) AND json_type(summary_json)='object'),
  reason TEXT,
  CHECK(status='AVAILABLE' OR (reason IS NOT NULL AND length(trim(reason))>0))
);
CREATE TABLE provenance (
  id TEXT PRIMARY KEY,
  method TEXT NOT NULL,
  descriptor_json TEXT NOT NULL CHECK(json_valid(descriptor_json) AND json_type(descriptor_json)='object')
);
CREATE TABLE artifact (
  id TEXT PRIMARY KEY CHECK(id!='source-master'),
  path TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL CHECK(length(sha256)=64),
  bytes INTEGER NOT NULL CHECK(bytes>=0),
  media_type TEXT NOT NULL,
  provenance_id TEXT NOT NULL REFERENCES provenance(id),
  summary_md TEXT NOT NULL,
  summary_json TEXT NOT NULL CHECK(json_valid(summary_json) AND json_type(summary_json)='object'),
  descriptor_json TEXT NOT NULL CHECK(json_valid(descriptor_json) AND json_type(descriptor_json)='object')
);
CREATE TABLE component_artifact (
  component_key TEXT NOT NULL REFERENCES component(key),
  artifact_id TEXT NOT NULL REFERENCES artifact(id),
  PRIMARY KEY(component_key,artifact_id)
);
-- Meaningful navigable subdivisions, not one row per dense feature frame.
-- locator_json specifies JSONL row IDs/ranges, NPZ keys/slices, JSON pointer,
-- whole file, or audio interval; offsets validated against actual artifact.
-- Virtual assets use assets/intervals.jsonl as primary artifact, with source
-- audio/recipe references in that record. Source-master is reserved in records.
CREATE TABLE part (
  id TEXT PRIMARY KEY,
  component_key TEXT NOT NULL REFERENCES component(key),
  artifact_id TEXT NOT NULL,
  label TEXT NOT NULL,
  kind TEXT NOT NULL,
  start_frame INTEGER,
  end_frame INTEGER,
  locator_json TEXT NOT NULL CHECK(json_valid(locator_json) AND json_type(locator_json)='object'),
  summary_md TEXT NOT NULL,
  summary_json TEXT NOT NULL CHECK(json_valid(summary_json) AND json_type(summary_json)='object'),
  state TEXT NOT NULL CHECK(state IN ('CANDIDATE','MEASURED','AMBIGUOUS','NOT_APPLICABLE','INDEPENDENTLY_VERIFIED')),
  FOREIGN KEY(component_key,artifact_id) REFERENCES component_artifact(component_key,artifact_id),
  CHECK((start_frame IS NULL AND end_frame IS NULL) OR
        (start_frame IS NOT NULL AND start_frame>=0 AND (end_frame IS NULL OR end_frame>start_frame)))
);
CREATE INDEX part_component_time ON part(component_key,start_frame,end_frame);
CREATE INDEX part_kind_time ON part(kind,start_frame,end_frame);
