# Authenticator component test inventory

Source collection: [`code/tests/component_tests/Authenticator/`](../../code/tests/component_tests/Authenticator/). The table follows the Bruno `info.seq` order. Test IDs and names come from each request definition; the endpoint column shows the HTTP method and path, while the inputs column shows query parameters and body. Bruno variables such as `{player-test-email}` are shown as declared and are resolved by the selected environment or preceding requests. A dash means no request body. These definitions do not prove that a run passed.

| Test number / ID in `tests` | Test name | Endpoint tested | Parameters / body passed |
|---|---|---|---|
| <small><code>Authenticator - Test 1</code></small> | Health - success | <code>GET /health</code> | no body |
| <small><code>Authenticator - Test 2</code></small> | Login - correct credentials | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 3</code></small> | Login - wrong password | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;WrongPassword123!&quot;}</code> |
| <small><code>Authenticator - Test 4</code></small> | Login - unknown email | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;unknown@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 5</code></small> | Login - invalid JSON object | <code>POST /auth/login</code> | json <code>[]</code> |
| <small><code>Authenticator - Test 6</code></small> | Introspect - valid session | <code>POST /introspect</code> | form-urlencoded <code>token={{componentToken}}, operation=access</code> |
| <small><code>Authenticator - Test 7</code></small> | Logout - revoke server session | <code>POST /auth/logout</code> | no body |
| <small><code>Authenticator - Test 8</code></small> | Introspect - revoked session | <code>POST /introspect</code> | form-urlencoded <code>token={{componentToken}}, operation=access</code> |
| <small><code>Authenticator - Test 9</code></small> | Logout - revoked token rejected | <code>POST /auth/logout</code> | no body |
| <small><code>Authenticator - Test 10</code></small> | Login - no service credential | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 11</code></small> | Login - wrong service credential | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 12</code></small> | Reserve - invalid email | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;invalid&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 13</code></small> | Reserve - short password | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;new@example.com&quot;,&quot;password&quot;:&quot;short&quot;}</code> |
| <small><code>Authenticator - Test 14</code></small> | Reserve - existing email rejected | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 15</code></small> | Reserve - new identity | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 16</code></small> | Account - pending | <code>GET /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 17</code></small> | Login - pending identity rejected | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 18</code></small> | Reserve - retry same email normalized | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot; NEW.AUTH@EXAMPLE.COM &quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 19</code></small> | Reserve - retry different password rejected | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;WrongPassword123!&quot;}</code> |
| <small><code>Authenticator - Test 20</code></small> | Account - activate | <code>POST /internal/credentials/{{pendingId}}/activate</code> | no body |
| <small><code>Authenticator - Test 21</code></small> | Account - repeat activation | <code>POST /internal/credentials/{{pendingId}}/activate</code> | no body |
| <small><code>Authenticator - Test 22</code></small> | Account - active | <code>GET /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 23</code></small> | Login - new active identity | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 24</code></small> | Login - second session | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 25</code></small> | Login - independent session | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;player.second@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 26</code></small> | Introspect - second session valid | <code>POST /introspect</code> | form-urlencoded <code>token={{secondToken}}, operation=access</code> |
| <small><code>Authenticator - Test 27</code></small> | Delete credentials - active account rejected | <code>DELETE /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 28</code></small> | Account - begin deletion | <code>POST /internal/credentials/{{pendingId}}/begin-deletion</code> | no body |
| <small><code>Authenticator - Test 29</code></small> | Account - repeat begin deletion | <code>POST /internal/credentials/{{pendingId}}/begin-deletion</code> | no body |
| <small><code>Authenticator - Test 30</code></small> | Account - deleting | <code>GET /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 31</code></small> | Introspect - normal access blocked | <code>POST /introspect</code> | form-urlencoded <code>token={{newToken}}, operation=access</code> |
| <small><code>Authenticator - Test 32</code></small> | Introspect - deletion retry allowed | <code>POST /introspect</code> | form-urlencoded <code>token={{newToken}}, operation=delete_account</code> |
| <small><code>Authenticator - Test 33</code></small> | Login - deleting account blocked | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 34</code></small> | Delete credentials - remove all sessions | <code>DELETE /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 35</code></small> | Delete credentials - repeat removal | <code>DELETE /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 36</code></small> | Introspect - first session revoked | <code>POST /introspect</code> | form-urlencoded <code>token={{newToken}}, operation=delete_account</code> |
| <small><code>Authenticator - Test 37</code></small> | Introspect - second session revoked | <code>POST /introspect</code> | form-urlencoded <code>token={{secondToken}}, operation=delete_account</code> |
| <small><code>Authenticator - Test 38</code></small> | Introspect - independent session preserved | <code>POST /introspect</code> | form-urlencoded <code>token={{independentToken}}, operation=access</code> |
| <small><code>Authenticator - Test 39</code></small> | Login - deleted account rejected | <code>POST /auth/login</code> | json <code>{&quot;email&quot;:&quot;new.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 40</code></small> | Reserve - rollback candidate | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;rollback.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 41</code></small> | Account - begin rollback | <code>POST /internal/credentials/{{rollbackId}}/begin-rollback</code> | no body |
| <small><code>Authenticator - Test 42</code></small> | Account - rolling back | <code>GET /internal/credentials/{{rollbackId}}</code> | no body |
| <small><code>Authenticator - Test 43</code></small> | Account - activation blocked during rollback | <code>POST /internal/credentials/{{rollbackId}}/activate</code> | no body |
| <small><code>Authenticator - Test 44</code></small> | Delete credentials - finish rollback | <code>DELETE /internal/credentials/{{rollbackId}}</code> | no body |
| <small><code>Authenticator - Test 45</code></small> | Reserve - email reusable after rollback | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;rollback.auth@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 46</code></small> | Introspect - forged token | <code>POST /introspect</code> | form-urlencoded <code>token=not-a-jwt, operation=access</code> |
| <small><code>Authenticator - Test 47</code></small> | Service policy - gateway cannot activate identity | <code>POST /internal/credentials/{{test-player-Id}}/activate</code> | no body |
| <small><code>Authenticator - Test 48</code></small> | Service policy - collector cannot remove identity | <code>DELETE /internal/credentials/{{test-player-Id}}</code> | no body |
| <small><code>Authenticator - Test 49</code></small> | Service policy - Player Manager cannot reserve credentials | <code>POST /internal/credentials</code> | json <code>{&quot;email&quot;:&quot;policy@example.com&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 50</code></small> | Token - JSON password grant | <code>POST /token</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;{{player-test-password}}&quot;}</code> |
| <small><code>Authenticator - Test 51</code></small> | Token - introspection of issued access token | <code>POST /introspect</code> | form-urlencoded <code>token={{passwordGrantToken}}</code> |
| <small><code>Authenticator - Test 52</code></small> | Token - form password grant | <code>POST /token</code> | form-urlencoded <code>username={{player-test-email}}, password={{player-test-password}}, grant_type=password</code> |
| <small><code>Authenticator - Test 53</code></small> | Token - wrong password | <code>POST /token</code> | json <code>{&quot;email&quot;:&quot;{{player-test-email}}&quot;,&quot;password&quot;:&quot;WrongPassword123!&quot;}</code> |
| <small><code>Authenticator - Test 54</code></small> | Token - unsupported grant | <code>POST /token</code> | form-urlencoded <code>grant_type=client_credentials, username={{player-test-email}}, password={{player-test-password}}</code> |
| <small><code>Authenticator - Test 55</code></small> | Introspect - valid signed control token | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureValidToken}}, operation=access</code> |
| <small><code>Authenticator - Test 56</code></small> | Introspect - expired signed JWT | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureExpiredToken}}, operation=access</code> |
| <small><code>Authenticator - Test 57</code></small> | Introspect - JWT signed by another RSA key | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureForeignToken}}, operation=access</code> |
| <small><code>Authenticator - Test 58</code></small> | Introspect - JWT with alg none | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureNoneToken}}, operation=access</code> |
| <small><code>Authenticator - Test 59</code></small> | Introspect - JWT with modified payload | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureTamperedToken}}, operation=access</code> |
| <small><code>Authenticator - Test 60</code></small> | Introspect - JWT with wrong issuer | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureWrongIssuerToken}}, operation=access</code> |
| <small><code>Authenticator - Test 61</code></small> | Introspect - JWT with wrong audience | <code>POST /introspect</code> | form-urlencoded <code>token={{fixtureWrongAudienceToken}}, operation=access</code> |
| <small><code>Authenticator - Test 62</code></small> | Account - deleted identity not found | <code>GET /internal/credentials/{{pendingId}}</code> | no body |
| <small><code>Authenticator - Test 63</code></small> | Account - deletion rejected for pending identity | <code>POST /internal/credentials/{{freshId}}/begin-deletion</code> | no body |
| <small><code>Authenticator - Test 64</code></small> | Account - rollback rejected for active identity | <code>POST /internal/credentials/{{test-player-Id}}/begin-rollback</code> | no body |
| <small><code>Authenticator - Test 65</code></small> | Introspect - no service credential | <code>POST /introspect</code> | form-urlencoded <code>token=invalid-token, operation=access</code> |
| <small><code>Authenticator - Hardening 1</code></small> | Reject NaN JSON number | <code>POST /auth/login</code> | text <code>{&quot;email&quot;:NaN,&quot;password&quot;:&quot;irrelevant&quot;}</code> |
| <small><code>Authenticator - Hardening 2</code></small> | Reject infinite JSON number | <code>POST /auth/login</code> | text <code>{&quot;email&quot;:1e999,&quot;password&quot;:&quot;irrelevant&quot;}</code> |
| <small><code>Authenticator - Hardening 3</code></small> | Reject overlong JSON string | <code>POST /auth/login</code> | text <code>{&quot;email&quot;:&quot;{{hardeningLongText}}&quot;,&quot;password&quot;:&quot;irrelevant&quot;}</code> |
| <small><code>Authenticator - Hardening 4</code></small> | Reject control character in JSON string | <code>POST /auth/login</code> | text <code>{&quot;email&quot;:&quot;bad\u0000@example.com&quot;,&quot;password&quot;:&quot;irrelevant&quot;}</code> |
