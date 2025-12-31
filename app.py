"""
🎯 Complete SQL Query System - Production Ready
Features: DB Config UI + Compiler Tab + Tamil/English Voice + History
October 30, 2025
"""

import streamlit as st
st.set_page_config(
    page_title="🎯 SQL Query System",
    page_icon="🎯",
    layout="wide"
)

import pandas as pd
import mysql.connector
from google import genai
from google.genai import types
import time
import re
import os
import tempfile
from datetime import datetime

try:
    import speech_recognition as sr
    TRANSCRIBE_AVAILABLE = True
except:
    TRANSCRIBE_AVAILABLE = False

try:
    from gtts import gTTS
    TTS_AVAILABLE = True
except:
    TTS_AVAILABLE = False

# ============================================================================
# DEFAULT CONFIG
# ============================================================================

DEFAULT_DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '0908',
    'database': 'company_db',
    'port': 3306,
     'autocommit':True,
    'raise_on_warnings': True
}

API_KEYS = ['AIzaSyCiqz_B9YTjdvyYovkDnOAPoxbuREYr_fk',
             'AIzaSyCfq-Is8nri9FfuQx5XcRCbqaXtAqc8H4g',
      'AIzaSyDUsIOiyS29baBZW_yS_ceMxM1OMC_aVc0',
       'AIzaSyARtl1-ZnHosQ30p_eQ-TLo-Xaa1y6_Ccg',
       'AIzaSyD9kHLLXwzyVkZjfk2WcTccCw0kZ3BCqEA','AIzaSyASnouxrgHjDv0gYOfWqzSkSe-gF9F4JlM','AIzaSyDjy8nn5GgBARwhmcyAiTS51kQ050zd4vk','AIzaSyABPPCScVo2hvzek-7uJA5TzNTATWjKSio','AIzaSyAFbZSDxv4sR1O2RI_0QGqXyePAO7BJAU4','AIzaSyCzXKxWSdFu9uWVp32grVSVmJkst_1As1k','AIzaSyDD7FG1je5J99BPMxIG4EvOqhoQ-8oqmeQ']

DATABASE_SCHEMA = """
Database: company_db

Tables:
1. employees (id, name, department, salary, join_date, email)
2. department (dept_id, dept_name, location, manager_id)
3. projects (project_id, project_name, emp_id, budget, start_date, end_date)
"""

# ============================================================================
# SESSION STATE
# ============================================================================

if 'db_config' not in st.session_state:
    st.session_state.db_config = DEFAULT_DB_CONFIG.copy()
if 'history' not in st.session_state:
    st.session_state.history = []
if 'current_query' not in st.session_state:
    st.session_state.current_query = ""
if 'compiler_sql' not in st.session_state:
    st.session_state.compiler_sql = ""
if 'db_connected' not in st.session_state:
    st.session_state.db_connected = False

# ============================================================================
# CLASSES
# ============================================================================

class AudioTranscriber:
    def __init__(self):
        self.available = TRANSCRIBE_AVAILABLE
        if self.available:
            self.recognizer = sr.Recognizer()
    
    def transcribe(self, audio_bytes):
        if not self.available:
            return None, "Install SpeechRecognition"
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as f:
                f.write(audio_bytes)
                temp_path = f.name
            with sr.AudioFile(temp_path) as source:
                audio_data = self.recognizer.record(source)
                text = self.recognizer.recognize_google(audio_data, language='en-US')
            os.unlink(temp_path)
            return text, None
        except Exception as e:
            return None, str(e)


class VoiceOutput:
    def __init__(self):
        self.available = TTS_AVAILABLE
    
    def text_to_speech(self, text, lang='en'):
        """Generate voice in Tamil or English"""
        if not self.available:
            return None, "Install gtts"
        try:
            text = text[:300]
            tts = gTTS(text=text, lang=lang, slow=False)
            fp = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
           
            tts.save(fp.name)
            with open(fp.name, 'rb') as f:
                audio = f.read()
            os.unlink(fp.name)
            return audio, None
        except Exception as e:
            return None, str(e)


class SQLCompiler:
    def compile(self, sql_query):
        try:
            result = {
                'type': self.get_type(sql_query),
                'tables': self.extract_tables(sql_query),
                'has_where': 'WHERE' in sql_query.upper(),
                'has_join': 'JOIN' in sql_query.upper(),
                'complexity': self.complexity(sql_query),
                'warnings': [],
                'suggestions': []
            }
            if not result['has_where'] and result['type'] in ['UPDATE', 'DELETE']:
                result['warnings'].append("⚠️ No WHERE - ALL rows affected!")
            if 'SELECT *' in sql_query.upper():
                result['suggestions'].append("💡 Select specific columns")
            return result, None
        except Exception as e:
            return None, str(e)
    
    def get_type(self, query):
        q = query.upper().strip()
        for t in ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE']:
            if q.startswith(t):
                return t
        return 'UNKNOWN'
    
    def extract_tables(self, query):
        tables = []
        patterns = [r'FROM\s+(\w+)', r'JOIN\s+(\w+)', r'INTO\s+(\w+)', r'UPDATE\s+(\w+)']
        for p in patterns:
            tables.extend(re.findall(p, query, re.IGNORECASE))
        return list(set(tables))
    
    def complexity(self, query):
        score = 0
        if 'JOIN' in query.upper(): score += 2
        if 'WHERE' in query.upper(): score += 1
        if 'GROUP BY' in query.upper(): score += 2
        return 'Simple' if score == 0 else 'Moderate' if score <= 3 else 'Complex'


class SQLGenerator:
    def __init__(self, api_keys):
        if isinstance(api_keys, str):
            api_keys = [api_keys]
        self.clients = []
        for key in api_keys:
            try:
                self.clients.append(genai.Client(api_key=key))
            except:
                pass
        self.models = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
        self.current = 0
        self.available = len(self.clients) > 0
    
    def generate(self, query):
        if not self.available:
            return None, "No API", None
        try:
            prompt = f"""Convert to MySQL (NO USE):
{get_live_schema()}
Question: {query}
Rules: Only SQL, no markdown
SQL:"""
            response = self.clients[0].models.generate_content(
                model=self.models[0],
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1)
            )
            sql = self.clean(response.text.strip())
            return sql, None, self.get_type(sql)
        except Exception as e:
            return None, str(e), None
    
    def clean(self, query):
        query = re.sub(r'```','', query)
        query = re.sub(r'```\n?', '', query)
        query = re.sub(r'USE\s+\w+\s*;?\s*', '', query, flags=re.IGNORECASE)
        query = ' '.join(query.split()).strip()
        if not query.endswith(';'):
            query += ';'
        return query
    
    def get_type(self, query):
        q = query.upper().strip()
        for t in ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP']:
            if q.startswith(t):
                return t
        return 'UNKNOWN'


class QueryExecutor:
    def __init__(self, config):
        self.config = config
    
    def test(self):
        try:
            conn = mysql.connector.connect(**self.config)
            conn.close()
            st.session_state.db_connected = True
            return True, "Connected"
        except Exception as e:
            st.session_state.db_connected = False
            return False, str(e)
    
    def execute(self, sql):
        conn = None
        cursor = None
        try:
            # Remove USE statements (Already handled)
            sql = re.sub(r'USE\s+\w+\s*;?\s*', '', sql, flags=re.IGNORECASE)

            conn = mysql.connector.connect(**self.config)
            cursor = conn.cursor(buffered=True)
            qtype = self.get_type(sql)

            start = time.time()

            # ✅ If query contains multiple statements (like CREATE + INSERT)
            if ';' in sql.strip().rstrip(';'):
                for res in cursor.execute(sql, multi=True):
                    if res.with_rows:
                        _ = res.fetchall()  # consume result set
                conn.commit()
                exec_time = time.time() - start
                return {
                    'affected': cursor.rowcount,
                    'time': exec_time,
                    'type': qtype
                }, None, qtype

            # ✅ Single statement query
            cursor.execute(sql)
            exec_time = time.time() - start

            if qtype == 'SELECT':
                results = cursor.fetchall()  # consume result
                columns = [d[0] for d in cursor.description] if cursor.description else []
                df = pd.DataFrame(results, columns=columns)
                return {
                    'data': df,
                    'rows': len(df),
                    'cols': len(columns),
                    'time': exec_time,
                    'type': qtype
                }, None, qtype
            else:
                affected = cursor.rowcount
                conn.commit()
                return {
                    'affected': affected,
                    'time': exec_time,
                    'type': qtype
                }, None, qtype

        except Exception as e:
            if conn:
                try:
                    conn.rollback()
                except:
                    pass
            return None, str(e), None

        finally:
            if cursor:
                try:
                    cursor.close()
                except:
                    pass
            if conn:
                try:
                    conn.close()
                except:
                    pass

    def load_sample_data(self):
        statements = [
            """CREATE TABLE IF NOT EXISTS employees (
                id INT PRIMARY KEY AUTO_INCREMENT,
                name VARCHAR(100), department VARCHAR(50),
                salary DECIMAL(10,2), join_date DATE, email VARCHAR(100)
            )""",
            """CREATE TABLE IF NOT EXISTS departments (
                dept_id INT PRIMARY KEY AUTO_INCREMENT,
                dept_name VARCHAR(100), location VARCHAR(100), manager_id INT
            )""",
            "TRUNCATE TABLE employees",
            "TRUNCATE TABLE departments",
            """INSERT INTO employees (name, department, salary, join_date, email) VALUES
                ('John Doe', 'Engineering', 75000, '2023-01-15', 'john@company.com'),
                ('Jane Smith', 'Marketing', 65000, '2023-02-20', 'jane@company.com'),
                ('Mike Johnson', 'Engineering', 80000, '2022-11-10', 'mike@company.com')
            """,
            """INSERT INTO departments(dept_name, location, manager_id) VALUES
                ('Engineering', 'Building A', 1),
                ('Marketing', 'Building B', 2)
            """
        ]
        try:
            conn = mysql.connector.connect(**self.config)
            cursor = conn.cursor(buffered=True)

            for stmt in statements:
                cursor.execute(stmt)

            conn.commit()
            cursor.close()
            conn.close()

            return True, "✅ Sample Data Loaded Successfully!"
        except Exception as e:
            return False, f"❌ Error: {e}"

    
    def get_type(self, query):
        q = query.upper().strip()
        for t in ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP']:
            if q.startswith(t):
                return t
        return 'UNKNOWN'
    


class QueryExplainer:
    def __init__(self, api_keys):
        if isinstance(api_keys, str):
            api_keys = [api_keys]
        self.clients = []
        for key in api_keys:
            try:
                self.clients.append(genai.Client(api_key=key))
            except:
                pass
        self.model = "gemini-2.5-flash-lite"
        self.available = len(self.clients) > 0
    
    def explain(self, sql, result, qtype, language='both'):
        """Generate explanation in English and Tamil"""
        if not self.available:
            return "Query executed.", ""
        
        try:
            # English explanation
            if qtype == 'SELECT':
                prompt = f"Explain in 2 sentences:\n{sql}\nReturned {result.get('rows', 0)} rows."
            else:
                prompt = f"Explain in 2 sentences:\n{sql}"
            
            response = self.clients[0].models.generate_content(
                model=self.model,
                contents=prompt
            )
            english = response.text.strip()
            
            # Tamil translation
            tamil = ""
            if language in ['both', 'tamil']:
                tamil_prompt = f"Translate to Tamil (simple words):\n{english}"
                tamil_response = self.clients[0].models.generate_content(
                    model=self.model,
                    contents=tamil_prompt
                )
                tamil = tamil_response.text.strip()
            
            return english, tamil
        except:
            return "Query executed.", ""

# ============================================================================
# INIT
# ============================================================================

@st.cache_resource
def init():
    return {
        'transcriber': AudioTranscriber(),
        'voice_output': VoiceOutput(),
        'sql_gen': SQLGenerator(API_KEYS),
        'compiler': SQLCompiler(),
        'explainer': QueryExplainer(API_KEYS)
    }

modules = init()

# Create executor with session config
executor = QueryExecutor(st.session_state.db_config)

# ============================================================================
# CSS
# ============================================================================

st.markdown("""<style>
.main-header {font-size: 2.5rem; font-weight: bold; 
background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
-webkit-background-clip: text; -webkit-text-fill-color: transparent; text-align: center;}
.compiler-box {background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%);
padding: 1.5rem; border-radius: 0.8rem; border-left: 5px solid #2196f3;}
.success-box {background: linear-gradient(135deg, #c8e6c9 0%, #a5d6a7 100%);
padding: 1.5rem; border-radius: 0.8rem; border-left: 5px solid #4caf50; color: #1b5e20;}
</style>""", unsafe_allow_html=True)

# ============================================================================
# HEADER
# ============================================================================

st.markdown('<h1 class="main-header">🎯 SQL Query System</h1>', unsafe_allow_html=True)

# ============================================================================
# SIDEBAR - DB CONFIG
# ============================================================================



with st.sidebar:
    st.header("🔧 Database Configuration")
    
    # ✅ FIXED: Different form key
    with st.form("database_config_form"):
        host = st.text_input("Host", value=st.session_state.db_config['host'])
        user = st.text_input("User", value=st.session_state.db_config['user'])
        password = st.text_input("Password", type="password", value=st.session_state.db_config['password'])
        database = st.text_input("Database", value=st.session_state.db_config['database'])
        port = st.number_input("Port", value=st.session_state.db_config['port'], min_value=1, max_value=65535)
        
        if st.form_submit_button("💾 Save & Connect", use_container_width=True):
            st.session_state.db_config = {
                'host': host,
                'user': user,
                'password': password,
                'database': database,
                'port': port
            }
            # ✅ Create new executor with updated config
            executor = QueryExecutor(st.session_state.db_config)
            success, msg = executor.test()
            if success:
                st.success("✅ Connected!")
                st.rerun()
            else:
                st.error("Failed Connection")
    
    st.markdown("---")
    
    # Connection Status
    if st.session_state.db_connected:
        st.success("✅ Connected")
    else:
        st.error("❌ Not Connected")
    
    st.markdown("---")
    
    # History in sidebar
    st.subheader("📜 Recent History")
    if st.session_state.history:
        for i, record in enumerate(reversed(st.session_state.history[-5:])):
            with st.expander(f"🕐 {record['time'][:16]}"):
                st.caption(f"**{record['type']}:** {record['query'][:40]}...")
                st.code(record['sql'], language="sql")
    else:
        st.info("No history yet")
    
    if st.button("🗑️ Clear History"):
        st.session_state.history = []
        st.rerun()
def get_live_schema():
    try:
        conn = mysql.connector.connect(**st.session_state.db_config)
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES;")
        tables = cursor.fetchall()
        
        schema_text = f"Database: {st.session_state.db_config['database']}\n\nTables:\n"
        for t in tables:
            table = t[0]
            cursor.execute(f"DESC {table};")
            cols = [row[0] for row in cursor.fetchall()]
            schema_text += f"- {table} ({', '.join(cols)})\n"
        
        cursor.close()
        conn.close()
        return schema_text
    except:
        return DATABASE_SCHEMA

# ============================================================================
# TABS
# ============================================================================

tab1, tab2, tab3 = st.tabs(["🗣️ Query", "🔧 SQL Compiler", "📜 History"])

# ============================================================================
# TAB 1: QUERY
# ============================================================================

# Replace Speech Input section in TAB 1 (around line 470-500)

with tab1:
    st.subheader("📝 Enter Query")
    
    input_mode = st.radio("Input Method:", ["💬 Text", "🎤 Speech"], horizontal=True)
    
    if input_mode == "💬 Text":
        user_query = st.text_area("Question:", placeholder="Example: Show all employees", 
                                  height=100, value=st.session_state.current_query)
        st.session_state.current_query = user_query
        
        if st.button("🔄 Clear"):
            st.session_state.current_query = ""
            st.rerun()
    else:
        # ✅ SPEECH INPUT MODE
        st.info("🎤 **Voice Input Mode** - Click below to record your query")
        
        audio_value = st.audio_input("🎙️ Record your voice", key="audio")
        
        if audio_value:
            st.success("✅ Audio recorded successfully!")
            st.audio(audio_value)  # Play back recorded audio
            
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("📝 Transcribe to Text", type="primary", use_container_width=True):
                    with st.spinner("🔄 Converting speech to text..."):
                        audio_bytes = audio_value.read()
                        text, error = modules['transcriber'].transcribe(audio_bytes)
                    
                    if error:
                        st.error(f"❌ Transcription Error: {error}")
                    else:
                        st.session_state.current_query = text
                        st.success("✅ Transcription complete!")
                        # ✅ Show transcribed text immediately
                        st.info(f"**📝 Transcribed Text:**\n\n{text}")
                        st.rerun()
            
            with col2:
                if st.button("◀️ Record New", use_container_width=True):
                    st.session_state.current_query = ""
                    st.rerun()
        
        # ✅ Display current transcribed query if exists
        if st.session_state.current_query:
            st.markdown("---")
            st.success(f"**✅ Current Query (Transcribed):**")
            st.info(st.session_state.current_query)
            user_query = st.session_state.current_query
    
    st.markdown("---")
    
    # Rest of the tab1 code continues...
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        execute_btn = st.button("▶️ Execute Query", type="primary", 
                               disabled=not st.session_state.current_query, 
                               use_container_width=True)

    
    with col2:
        show_compiler = st.checkbox("📊 Compiler", value=True)
    with col3:
        show_explanation = st.checkbox("💡 Explanation", value=True)
    
    # ============================================================================
# TAB 1: QUERY - EXECUTE SECTION (REPLACE ENTIRE SECTION)
# ============================================================================

if execute_btn and st.session_state.current_query:
    st.info(f"**📝 Query:** {st.session_state.current_query}")
    
    with st.spinner("🤖 Generating SQL..."):
        sql, error, qtype = modules['sql_gen'].generate(st.session_state.current_query)
    
    if error:
        st.error(f"❌ {error}")
        st.stop()
    
    # Show generated SQL
    st.code(sql, language="sql")
    
    # Show Compiler Analysis
    if show_compiler:
        comp, _ = modules['compiler'].compile(sql)
        if comp:
            st.markdown('<div class="compiler-box">', unsafe_allow_html=True)
            col1, col2, col3 = st.columns(3)
            col1.metric("📊 Type", comp['type'])
            col2.metric("⚡ Complexity", comp['complexity'])
            col3.metric("📋 Tables", len(comp['tables']))
            for w in comp['warnings']:
                st.warning(w)
            st.markdown('</div>', unsafe_allow_html=True)
    
    # ✅ DELETE/DROP/UPDATE CONFIRMATION
    if qtype in ['DELETE', 'DROP', 'UPDATE', 'TRUNCATE']:
        st.error(f"🚨 WARNING: {qtype} OPERATION!")
        st.warning("This will permanently modify your data!")
        st.write(f"**SQL Query:**\n``````")
        
        col1, col2, col3 = st.columns(3)
       
        
       
    # ✅ Execute Query
    with st.spinner("⚙️ Executing..."):
        result, error, _ = executor.execute(sql)
    
    if error:
        st.error(f"❌ {error}")
        st.stop()
    
    # ✅ Display Results
    st.markdown("### 📊 Results")
    
    if qtype == 'SELECT':
        data = result.get('data')
        if data is not None and len(data) > 0:
            col1, col2, col3 = st.columns(3)
            col1.metric("📝 Rows", result.get('rows', 0))
            col2.metric("📂 Columns", result.get('cols', 0))
            col3.metric("⏱️ Time", f"{result.get('time', 0):.3f}s")
            
            st.dataframe(data, use_container_width=True, height=400)
           
            # Download option
            csv = data.to_csv(index=False)
            st.download_button(
                "📥 Download CSV",
                csv,
                f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                "text/csv"
            )
        else:
            st.warning("⚠️ No results found")
    
    elif qtype in ['INSERT', 'UPDATE', 'DELETE', 'TRUNCATE', 'DROP', 'CREATE', 'ALTER']:
        # ✅ INSERT/UPDATE/DELETE/etc SUCCESS
        affected = result.get('affected', 0)
        exec_time = result.get('time', 0)
        
        st.success(f"✅ {qtype} Operation Successful!")
        
        col1, col2 = st.columns(2)
        col1.metric("📊 Rows Affected", affected)
        col2.metric("⏱️ Time", f"{exec_time:.3f}s")
        
        st.balloons()  # Celebration!
        
        # Show status message
        if qtype == 'DELETE':
            st.info(f"🗑️ Deleted {affected} row(s) from database")
        elif qtype == 'UPDATE':
            st.info(f"✏️ Updated {affected} row(s) in database")
        elif qtype == 'INSERT':
            st.info(f"➕ Inserted {affected} new row(s) into database")
    
    # ✅ Show Explanation
    if show_explanation:
        st.markdown("### 💡 Explanation")
        english, tamil = modules['explainer'].explain(sql, result, qtype, 'both')
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**🇬🇧 English:**")
            st.markdown(f'<div class="success-box">{english}</div>', unsafe_allow_html=True)
            
            if st.button("🔊 Play English", key=f"play_en_{qtype}"):
                    audio, _ = modules['voice_output'].text_to_speech(english, lang='en')
                    st.audio(audio, format='audio/mp3')
        
        with col2:
            if tamil:
                st.markdown("**🇮🇳 Tamil:**")
                st.markdown(f'<div class="success-box">{tamil}</div>', unsafe_allow_html=True)
                
                if st.button("🔊 Play Tamil", key=f"play_ta_{qtype}"):
                    audio, _ = modules['voice_output'].text_to_speech(tamil, lang='ta')
                    if audio:
                        st.audio(audio, format='audio/mp3')


    # ✅ Save to History
    st.session_state.history.append({
        'time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'query': st.session_state.current_query,
        'sql': sql,
        'type': qtype
    })
    
    st.markdown("---")
    st.success("✅ Query Execution Complete!")


# ============================================================================
# TAB 2: SQL COMPILER
# ============================================================================

with tab2:
    st.markdown("## 🔧 SQL Compiler & Test Runner")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("📥 Load Sample Data", type="primary", use_container_width=True):
            success, msg = executor.load_sample_data()
            if success:
                 st.success(msg)
            else:
                 st.error(msg)

    with col2:
        if st.button("🔌 Test Connection", use_container_width=True):
            success, msg = executor.test()
            if success:
             st.success(msg)
            else:
             st.error(msg)
    with col3:
        if st.button("📚 View Schema", use_container_width=True):
            st.code(DATABASE_SCHEMA)
    
    st.markdown("---")
    
    sql_input = st.text_area("✍️ Write SQL Query:", 
                             placeholder="SELECT * FROM employees;",
                             height=150,
                             value=st.session_state.compiler_sql)
    st.session_state.compiler_sql = sql_input
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🔍 Analyze", disabled=not sql_input, use_container_width=True):
            comp, _ = modules['compiler'].compile(sql_input)
            if comp:
                st.markdown('<div class="compiler-box">', unsafe_allow_html=True)
                col1, col2, col3 = st.columns(3)
                col1.metric("Type", comp['type'])
                col2.metric("Complexity", comp['complexity'])
                col3.metric("Tables", len(comp['tables']))
                st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        if st.button("▶️ Run Query", type="primary", disabled=not sql_input, use_container_width=True):
            result, error, qtype = executor.execute(sql_input)
            if error:
                st.error(error)
            elif qtype == 'SELECT':
                st.dataframe(result['data'], use_container_width=True)
            else:
                st.success(f"{qtype}: {result.get('affected', 0)} rows")
    
    with col3:
        if st.button("🔄 Clear SQL", use_container_width=True):
            st.session_state.compiler_sql = ""
            st.rerun()

# ============================================================================
# TAB 3: HISTORY
# ============================================================================

with tab3:
    st.markdown("## 📜 Complete Query History")
    
    if st.session_state.history:
        for i, record in enumerate(reversed(st.session_state.history)):
            with st.expander(f"🕐 {record['time']} - {record['type']} Query"):
                st.write(f"**❓ Question:** {record['query']}")
                st.code(record['sql'], language="sql")
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.button(f"🔄 Reuse in Query Tab", key=f"reuse_query_{i}"):
                        st.session_state.current_query = record['query']
                        st.success("✅ Copied to Query tab!")
                with col2:
                    if st.button(f"📋 Copy SQL to Compiler", key=f"reuse_compiler_{i}"):
                        st.session_state.compiler_sql = record['sql']
                        st.success("✅ Copied to Compiler tab!")
    else:
        st.info("📭 No queries executed yet. Start by running a query in the Query tab!")

# Footer
st.markdown("---")
st.markdown("""<div style='text-align: center; padding: 1rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 0.5rem;'>
<strong>🚀 Complete SQL Query System</strong><br>
<small>DB Config + Compiler + Tamil/English Voice + History</small>
</div>""", unsafe_allow_html=True)
 