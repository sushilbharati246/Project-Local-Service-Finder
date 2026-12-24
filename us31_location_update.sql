USE local_service_finder_merged;
ALTER TABLE providers
  ADD COLUMN latitude DECIMAL(10,7) NULL,
  ADD COLUMN longitude DECIMAL(10,7) NULL;
CREATE INDEX idx_providers_geo_status ON providers (verification_status, latitude, longitude);
