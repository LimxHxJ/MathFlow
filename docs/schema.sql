PRAGMA foreign_keys=ON;

CREATE TABLE answers (
	id INTEGER NOT NULL, 
	recipient_id INTEGER NOT NULL, 
	item_id INTEGER NOT NULL, 
	response TEXT NOT NULL, 
	is_correct BOOLEAN, 
	elapsed_seconds INTEGER NOT NULL, 
	bookmarked BOOLEAN DEFAULT '0' NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (recipient_id, item_id), 
	CHECK (elapsed_seconds >= 0), 
	FOREIGN KEY(recipient_id) REFERENCES assignment_recipients (id), 
	FOREIGN KEY(item_id) REFERENCES assignment_items (id)
);

CREATE TABLE assignment_items (
	id INTEGER NOT NULL, 
	assignment_id INTEGER NOT NULL, 
	question_version_id INTEGER NOT NULL, 
	position INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (assignment_id, position), 
	UNIQUE (assignment_id, question_version_id), 
	FOREIGN KEY(assignment_id) REFERENCES assignments (id), 
	FOREIGN KEY(question_version_id) REFERENCES question_versions (id)
);

CREATE TABLE assignment_recipients (
	id INTEGER NOT NULL, 
	assignment_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	submitted_at VARCHAR(35), 
	score INTEGER, 
	revision INTEGER DEFAULT '0' NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (assignment_id, student_id), 
	CHECK (status in ('assigned','in_progress','submitted')), 
	FOREIGN KEY(assignment_id) REFERENCES assignments (id), 
	FOREIGN KEY(student_id) REFERENCES users (id)
);

CREATE TABLE assignments (
	id INTEGER NOT NULL, 
	classroom_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	due_at VARCHAR(35), 
	status VARCHAR(20) NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	published_at VARCHAR(35), 
	PRIMARY KEY (id), 
	CHECK (status in ('draft','published','archived')), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id)
);

CREATE TABLE board_comments (
	id INTEGER NOT NULL, 
	post_id INTEGER NOT NULL, 
	author_id INTEGER NOT NULL, 
	body TEXT NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(post_id) REFERENCES board_posts (id), 
	FOREIGN KEY(author_id) REFERENCES users (id)
);

CREATE TABLE board_posts (
	id INTEGER NOT NULL, 
	classroom_id INTEGER NOT NULL, 
	author_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	body TEXT NOT NULL, 
	notice BOOLEAN NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id), 
	FOREIGN KEY(author_id) REFERENCES users (id)
);

CREATE TABLE classrooms (
	id INTEGER NOT NULL, 
	teacher_id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	grade VARCHAR(30) NOT NULL, 
	archived BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(teacher_id) REFERENCES users (id)
);

CREATE TABLE concepts (
	id INTEGER NOT NULL, 
	code VARCHAR(30) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	unit VARCHAR(100) NOT NULL, 
	course VARCHAR(80) NOT NULL, 
	grade VARCHAR(30) NOT NULL, 
	school_level VARCHAR(30) NOT NULL, 
	subunit VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE enrollments (
	classroom_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	PRIMARY KEY (classroom_id, student_id), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id), 
	FOREIGN KEY(student_id) REFERENCES users (id)
);

CREATE TABLE map_layouts (
	scope VARCHAR(100) NOT NULL, 
	positions JSON NOT NULL, 
	PRIMARY KEY (scope)
);

CREATE TABLE practice_attempts (
	id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	source_answer_id INTEGER NOT NULL, 
	question_version_id INTEGER NOT NULL, 
	mode VARCHAR(20) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	response TEXT NOT NULL, 
	is_correct BOOLEAN, 
	elapsed_seconds INTEGER NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	submitted_at VARCHAR(35), 
	PRIMARY KEY (id), 
	CHECK (mode in ('retry','similar')), 
	CHECK (status in ('in_progress','submitted')), 
	CHECK (elapsed_seconds >= 0), 
	FOREIGN KEY(student_id) REFERENCES users (id), 
	FOREIGN KEY(source_answer_id) REFERENCES answers (id), 
	FOREIGN KEY(question_version_id) REFERENCES question_versions (id)
);

CREATE TABLE prerequisites (
	concept_id INTEGER NOT NULL, 
	prerequisite_id INTEGER NOT NULL, 
	PRIMARY KEY (concept_id, prerequisite_id), 
	CHECK (concept_id != prerequisite_id), 
	FOREIGN KEY(concept_id) REFERENCES concepts (id), 
	FOREIGN KEY(prerequisite_id) REFERENCES concepts (id)
);

CREATE TABLE question_versions (
	id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	version INTEGER NOT NULL, 
	concept_id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	prompt TEXT NOT NULL, 
	options JSON NOT NULL, 
	answer TEXT NOT NULL, 
	explanation TEXT NOT NULL, 
	difficulty INTEGER NOT NULL, 
	source VARCHAR(200) NOT NULL, 
	intent TEXT NOT NULL, 
	expected_seconds INTEGER NOT NULL, 
	review_status VARCHAR(20) NOT NULL, 
	review_note TEXT NOT NULL, 
	reviewed_at VARCHAR(35), 
	seed_key VARCHAR(80), 
	PRIMARY KEY (id), 
	UNIQUE (question_id, version), 
	CHECK (difficulty between 1 and 5), 
	CHECK (kind in ('choice','numeric','boolean')), 
	FOREIGN KEY(question_id) REFERENCES questions (id), 
	FOREIGN KEY(concept_id) REFERENCES concepts (id)
);

CREATE TABLE questions (
	id INTEGER NOT NULL, 
	active BOOLEAN NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE remediation_plans (
	id INTEGER NOT NULL, 
	classroom_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	concept_id INTEGER NOT NULL, 
	baseline_recipient_id INTEGER NOT NULL, 
	practice_assignment_id INTEGER NOT NULL, 
	reassessment_assignment_id INTEGER, 
	snapshot JSON NOT NULL, 
	cancelled BOOLEAN NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(classroom_id) REFERENCES classrooms (id), 
	FOREIGN KEY(student_id) REFERENCES users (id), 
	FOREIGN KEY(concept_id) REFERENCES concepts (id), 
	FOREIGN KEY(baseline_recipient_id) REFERENCES assignment_recipients (id), 
	UNIQUE (practice_assignment_id), 
	FOREIGN KEY(practice_assignment_id) REFERENCES assignments (id), 
	UNIQUE (reassessment_assignment_id), 
	FOREIGN KEY(reassessment_assignment_id) REFERENCES assignments (id)
);

CREATE TABLE retired_seeds (
	"key" VARCHAR(80) NOT NULL, 
	PRIMARY KEY ("key")
);

CREATE TABLE sessions (
	token_hash VARCHAR(64) NOT NULL, 
	user_id INTEGER NOT NULL, 
	expires_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (token_hash), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE users (
	id INTEGER NOT NULL, 
	username VARCHAR(80) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	password_hash VARCHAR(200) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role in ('teacher','student','admin')), 
	UNIQUE (username)
);

CREATE INDEX ix_answers_recipient_id ON answers (recipient_id);

CREATE INDEX ix_assignment_items_assignment_id ON assignment_items (assignment_id);

CREATE INDEX ix_assignment_recipients_assignment_id ON assignment_recipients (assignment_id);

CREATE INDEX ix_assignment_recipients_student_id ON assignment_recipients (student_id);

CREATE INDEX ix_assignments_classroom_id ON assignments (classroom_id);

CREATE INDEX ix_board_comments_post_id ON board_comments (post_id);

CREATE INDEX ix_board_posts_classroom_id ON board_posts (classroom_id);

CREATE INDEX ix_classrooms_teacher_id ON classrooms (teacher_id);

CREATE INDEX ix_practice_attempts_source_answer_id ON practice_attempts (source_answer_id);

CREATE INDEX ix_practice_attempts_student_id ON practice_attempts (student_id);

CREATE INDEX ix_question_versions_question_id ON question_versions (question_id);

CREATE UNIQUE INDEX ix_question_versions_seed_key ON question_versions(seed_key);

CREATE INDEX ix_remediation_plans_classroom_id ON remediation_plans (classroom_id);

CREATE INDEX ix_remediation_plans_student_id ON remediation_plans (student_id);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);
