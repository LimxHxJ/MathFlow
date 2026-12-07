-- Reference DDL generated from current ORM. Provision via app.init_postgres.

CREATE SCHEMA IF NOT EXISTS mathflow;

CREATE TABLE mathflow.concepts (
	id SERIAL NOT NULL, 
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

CREATE TABLE mathflow.map_layouts (
	scope VARCHAR(100) NOT NULL, 
	positions JSON NOT NULL, 
	PRIMARY KEY (scope)
);

CREATE TABLE mathflow.questions (
	id SERIAL NOT NULL, 
	active BOOLEAN NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE mathflow.retired_seeds (
	key VARCHAR(80) NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE mathflow.users (
	id SERIAL NOT NULL, 
	username VARCHAR(80) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	password_hash VARCHAR(200) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role in ('teacher','student','admin')), 
	UNIQUE (username)
);

CREATE TABLE mathflow.classrooms (
	id SERIAL NOT NULL, 
	teacher_id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	grade VARCHAR(30) NOT NULL, 
	archived BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(teacher_id) REFERENCES mathflow.users (id)
);

CREATE INDEX ix_mathflow_classrooms_teacher_id ON mathflow.classrooms (teacher_id);

CREATE TABLE mathflow.prerequisites (
	concept_id INTEGER NOT NULL, 
	prerequisite_id INTEGER NOT NULL, 
	PRIMARY KEY (concept_id, prerequisite_id), 
	CHECK (concept_id != prerequisite_id), 
	FOREIGN KEY(concept_id) REFERENCES mathflow.concepts (id), 
	FOREIGN KEY(prerequisite_id) REFERENCES mathflow.concepts (id)
);

CREATE TABLE mathflow.question_versions (
	id SERIAL NOT NULL, 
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
	FOREIGN KEY(question_id) REFERENCES mathflow.questions (id), 
	FOREIGN KEY(concept_id) REFERENCES mathflow.concepts (id)
);

CREATE INDEX ix_mathflow_question_versions_question_id ON mathflow.question_versions (question_id);

CREATE UNIQUE INDEX ix_question_versions_seed_key ON mathflow.question_versions (seed_key);

CREATE TABLE mathflow.sessions (
	token_hash VARCHAR(64) NOT NULL, 
	user_id INTEGER NOT NULL, 
	expires_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (token_hash), 
	FOREIGN KEY(user_id) REFERENCES mathflow.users (id)
);

CREATE INDEX ix_mathflow_sessions_user_id ON mathflow.sessions (user_id);

CREATE TABLE mathflow.assignments (
	id SERIAL NOT NULL, 
	classroom_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	due_at VARCHAR(35), 
	status VARCHAR(20) NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	published_at VARCHAR(35), 
	PRIMARY KEY (id), 
	CHECK (status in ('draft','published','archived')), 
	FOREIGN KEY(classroom_id) REFERENCES mathflow.classrooms (id)
);

CREATE INDEX ix_mathflow_assignments_classroom_id ON mathflow.assignments (classroom_id);

CREATE TABLE mathflow.board_posts (
	id SERIAL NOT NULL, 
	classroom_id INTEGER NOT NULL, 
	author_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	body TEXT NOT NULL, 
	notice BOOLEAN NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(classroom_id) REFERENCES mathflow.classrooms (id), 
	FOREIGN KEY(author_id) REFERENCES mathflow.users (id)
);

CREATE INDEX ix_mathflow_board_posts_classroom_id ON mathflow.board_posts (classroom_id);

CREATE TABLE mathflow.enrollments (
	classroom_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	PRIMARY KEY (classroom_id, student_id), 
	FOREIGN KEY(classroom_id) REFERENCES mathflow.classrooms (id), 
	FOREIGN KEY(student_id) REFERENCES mathflow.users (id)
);

CREATE TABLE mathflow.assignment_items (
	id SERIAL NOT NULL, 
	assignment_id INTEGER NOT NULL, 
	question_version_id INTEGER NOT NULL, 
	position INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (assignment_id, position), 
	UNIQUE (assignment_id, question_version_id), 
	FOREIGN KEY(assignment_id) REFERENCES mathflow.assignments (id), 
	FOREIGN KEY(question_version_id) REFERENCES mathflow.question_versions (id)
);

CREATE INDEX ix_mathflow_assignment_items_assignment_id ON mathflow.assignment_items (assignment_id);

CREATE TABLE mathflow.assignment_recipients (
	id SERIAL NOT NULL, 
	assignment_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	submitted_at VARCHAR(35), 
	score INTEGER, 
	revision INTEGER DEFAULT '0' NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (assignment_id, student_id), 
	CHECK (status in ('assigned','in_progress','submitted')), 
	FOREIGN KEY(assignment_id) REFERENCES mathflow.assignments (id), 
	FOREIGN KEY(student_id) REFERENCES mathflow.users (id)
);

CREATE INDEX ix_mathflow_assignment_recipients_assignment_id ON mathflow.assignment_recipients (assignment_id);

CREATE INDEX ix_mathflow_assignment_recipients_student_id ON mathflow.assignment_recipients (student_id);

CREATE TABLE mathflow.board_comments (
	id SERIAL NOT NULL, 
	post_id INTEGER NOT NULL, 
	author_id INTEGER NOT NULL, 
	body TEXT NOT NULL, 
	created_at VARCHAR(35) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(post_id) REFERENCES mathflow.board_posts (id), 
	FOREIGN KEY(author_id) REFERENCES mathflow.users (id)
);

CREATE INDEX ix_mathflow_board_comments_post_id ON mathflow.board_comments (post_id);

CREATE TABLE mathflow.answers (
	id SERIAL NOT NULL, 
	recipient_id INTEGER NOT NULL, 
	item_id INTEGER NOT NULL, 
	response TEXT NOT NULL, 
	is_correct BOOLEAN, 
	elapsed_seconds INTEGER NOT NULL, 
	bookmarked BOOLEAN DEFAULT false NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (recipient_id, item_id), 
	CHECK (elapsed_seconds >= 0), 
	FOREIGN KEY(recipient_id) REFERENCES mathflow.assignment_recipients (id), 
	FOREIGN KEY(item_id) REFERENCES mathflow.assignment_items (id)
);

CREATE INDEX ix_mathflow_answers_recipient_id ON mathflow.answers (recipient_id);

CREATE TABLE mathflow.remediation_plans (
	id SERIAL NOT NULL, 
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
	FOREIGN KEY(classroom_id) REFERENCES mathflow.classrooms (id), 
	FOREIGN KEY(student_id) REFERENCES mathflow.users (id), 
	FOREIGN KEY(concept_id) REFERENCES mathflow.concepts (id), 
	FOREIGN KEY(baseline_recipient_id) REFERENCES mathflow.assignment_recipients (id), 
	UNIQUE (practice_assignment_id), 
	FOREIGN KEY(practice_assignment_id) REFERENCES mathflow.assignments (id), 
	UNIQUE (reassessment_assignment_id), 
	FOREIGN KEY(reassessment_assignment_id) REFERENCES mathflow.assignments (id)
);

CREATE INDEX ix_mathflow_remediation_plans_classroom_id ON mathflow.remediation_plans (classroom_id);

CREATE INDEX ix_mathflow_remediation_plans_student_id ON mathflow.remediation_plans (student_id);

CREATE TABLE mathflow.practice_attempts (
	id SERIAL NOT NULL, 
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
	FOREIGN KEY(student_id) REFERENCES mathflow.users (id), 
	FOREIGN KEY(source_answer_id) REFERENCES mathflow.answers (id), 
	FOREIGN KEY(question_version_id) REFERENCES mathflow.question_versions (id)
);

CREATE INDEX ix_mathflow_practice_attempts_source_answer_id ON mathflow.practice_attempts (source_answer_id);

CREATE INDEX ix_mathflow_practice_attempts_student_id ON mathflow.practice_attempts (student_id);
