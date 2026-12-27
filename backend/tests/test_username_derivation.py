"""Tests for OAuth username derivation from email addresses."""

from app.models import User
from app.utils import derive_username_from_email, generate_available_username


class TestDeriveUsernameFromEmail:
    def test_custom_domain_appends_domain_without_tld(self):
        assert derive_username_from_email("sales@scubafoobar.com") == "sales_scubafoobar"

    def test_subdomain_uses_registrable_domain(self):
        assert derive_username_from_email("sales@mail.scubafoobar.com") == "sales_scubafoobar"

    def test_multi_label_public_suffix(self):
        assert derive_username_from_email("sales@diveshop.co.uk") == "sales_diveshop"
        assert derive_username_from_email("manuel@delatorre.com.mx") == "manuel_delatorre"

    def test_common_domain_keeps_local_part(self):
        assert derive_username_from_email("first.last@gmail.com") == "first_last"

    def test_consumer_domain_variants_keep_local_part(self):
        assert derive_username_from_email("eleanna.papakosta@yahoo.gr") == "eleanna_papakosta"
        assert derive_username_from_email("jhorky@web.de") == "jhorky"
        assert derive_username_from_email("denisbrossier@wanadoo.fr") == "denisbrossier"

    def test_common_domain_strips_plus_addressing(self):
        assert derive_username_from_email("first.last+spam@gmail.com") == "first_last"

    def test_custom_domain_strips_plus_addressing(self):
        assert derive_username_from_email("sales+news@scubafoobar.com") == "sales_scubafoobar"

    def test_hyphenated_domain_becomes_underscore(self):
        assert derive_username_from_email("sales@scuba-foobar.com") == "sales_scuba_foobar"

    def test_reserved_local_part_carries_domain_even_on_common_domain(self):
        assert derive_username_from_email("hello@gmail.com") == "hello_gmail"

    def test_non_reserved_local_part_on_common_domain_has_no_suffix(self):
        assert derive_username_from_email("ocean.diver@outlook.com") == "ocean_diver"

    def test_example_domain_is_not_an_identity(self):
        assert derive_username_from_email("taken.name@example.com") == "taken_name"

    def test_result_is_capped_at_50_characters(self):
        email = "a" * 60 + "@" + "b" * 60 + ".com"
        username = derive_username_from_email(email)
        assert len(username) == 50
        assert username == username.rstrip("_")

    def test_unsanitizable_local_part_uses_fallback(self):
        assert derive_username_from_email("销售@scubafoobar.com") == "user_scubafoobar"

    def test_custom_fallback_is_used_and_suffixed(self):
        username = derive_username_from_email("+++@scubafoobar.com", fallback="apple_diver")
        assert username == "apple_diver_scubafoobar"

    def test_force_domain_suffix_on_consumer_domain(self):
        username = derive_username_from_email("george@gmail.com", force_domain_suffix=True)
        assert username == "george_gmail"


class TestGenerateAvailableUsername:
    def _add_user(self, db_session, username, email):
        db_session.add(
            User(
                username=username,
                email=email,
                password_hash="dummy",
                enabled=True,
            )
        )
        db_session.commit()

    def test_plain_name_when_free(self, db_session):
        assert generate_available_username(db_session, "george@gmail.com") == "george"

    def test_consumer_collision_falls_back_to_domain(self, db_session):
        """george@yahoo.gr signing up after george@yahoo.com gets george_yahoo."""
        self._add_user(db_session, "george", "george@yahoo.com")

        assert generate_available_username(db_session, "george@yahoo.gr") == "george_yahoo"

    def test_counter_when_domain_variant_taken_too(self, db_session):
        self._add_user(db_session, "george", "george@icloud.com")
        self._add_user(db_session, "george_gmail", "george2@icloud.com")

        username = generate_available_username(db_session, "george@gmail.com")
        assert username == "george_gmail_1"

    def test_custom_domain_collision_uses_counter(self, db_session):
        """Custom domains already carry the domain, so collisions go to the counter."""
        self._add_user(db_session, "sales_scubafoobar", "sales@scubafoobar.com")

        username = generate_available_username(db_session, "sales@scubafoobar.com")
        assert username == "sales_scubafoobar_1"
