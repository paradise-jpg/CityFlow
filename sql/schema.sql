CREATE TABLE IF NOT EXISTS experiments(
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 created_at DATETIME NOT NULL, label VARCHAR(80) NOT NULL,
 scenario JSON NOT NULL, signature CHAR(64) NOT NULL, engine_version VARCHAR(24) NOT NULL,
 INDEX ix_signature(signature), INDEX ix_created(created_at)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS outcomes(
 experiment BIGINT NOT NULL, policy SMALLINT NOT NULL, requests INT NOT NULL,
 miss INT NOT NULL, blocked INT NOT NULL, meters INT NOT NULL, delivered INT NOT NULL,
 PRIMARY KEY(experiment,policy), FOREIGN KEY(experiment) REFERENCES experiments(id),
 CHECK (requests >= miss AND miss >= 0), CHECK (policy BETWEEN 0 AND 2)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS station_outcomes(
 experiment BIGINT NOT NULL,policy SMALLINT NOT NULL,station VARCHAR(12) NOT NULL,
 final_stock INT NOT NULL,requests INT NOT NULL,miss INT NOT NULL,blocked INT NOT NULL,
 delivered INT NOT NULL,collected INT NOT NULL,waiting INT NOT NULL,
 PRIMARY KEY(experiment,policy,station), INDEX ix_site(station,policy),
 FOREIGN KEY(experiment,policy) REFERENCES outcomes(experiment,policy)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS transfers(
 experiment BIGINT NOT NULL,policy SMALLINT NOT NULL,seq INT NOT NULL,
 start_min INT NOT NULL,truck INT NOT NULL,origin VARCHAR(12) NOT NULL,
 pickup VARCHAR(12) NOT NULL,destination VARCHAR(12) NOT NULL,
 pickup_min INT NOT NULL,delivery_min INT NOT NULL,planned INT NOT NULL,
 loaded INT NOT NULL,unloaded INT NOT NULL,meters INT NOT NULL,
 PRIMARY KEY(experiment,policy,seq),
 FOREIGN KEY(experiment,policy) REFERENCES outcomes(experiment,policy),
 CHECK (delivery_min > pickup_min AND pickup_min >= start_min)
) ENGINE=InnoDB;
