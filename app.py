import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ตั้งค่าหน้าเว็บ
st.set_page_config(page_title="PM 10 Analyzer", layout="wide")
st.title("🌬️ PM 10 Analyzer")

# --- 1. จัดการ Session State ---
if 'data' not in st.session_state:
    st.session_state.data = None
if 'file_name' not in st.session_state:
    st.session_state.file_name = None

# --- 2. ส่วนอัปโหลดไฟล์ (หน้าหลักด้านบนสุด) ---
uploaded_file = st.file_uploader("เลือกไฟล์ CSV (exported-data.csv)", type=["csv"])

if uploaded_file is not None:
    if st.session_state.file_name != uploaded_file.name:
        try:
            df_temp = pd.read_csv(uploaded_file)
            time_col = 'updated_at'
            pm_col = 'Value 2'

            if time_col not in df_temp.columns or pm_col not in df_temp.columns:
                st.error(f"ไม่พบคอลัมน์ '{time_col}' หรือ '{pm_col}'")
                st.stop()
            else:
                df_temp[time_col] = pd.to_datetime(df_temp[time_col], errors='coerce')
                df_temp = df_temp.dropna(subset=[time_col, pm_col]).sort_values(by=time_col)
                st.session_state.data = df_temp
                st.session_state.file_name = uploaded_file.name
        except Exception as e:
            st.error(f"อ่านไฟล์ไม่ได้: {e}")

# --- 3. เริ่มการทำงานเมื่อมีข้อมูล ---
if st.session_state.data is not None:
    df = st.session_state.data
    time_col = 'updated_at'
    pm_col = 'Value 2'

    # ==========================================
    # 🟡 ส่วน SIDEBAR (เครื่องมือตั้งค่า & แก้ไข)
    # ==========================================
    with st.sidebar:
        st.header("⚙️ ตั้งค่าการวิเคราะห์")
        threshold = st.number_input("ค่ามาตรฐาน PM 10", min_value=0.0, value=50.0, step=1.0)
        
        # --- คำนวณ Event ก่อนเพื่อเอาไปใช้ใน Sidebar ---
        exceed_mask = df[pm_col] > threshold
        df['is_exceed'] = exceed_mask
        df['event_group'] = (df['is_exceed'] != df['is_exceed'].shift()).cumsum()
        
        events = []
        for group_id, group_data in df[df['is_exceed'] == True].groupby('event_group'):
            start_time = group_data[time_col].iloc[0]
            end_time = group_data[time_col].iloc[-1]
            duration = (end_time - start_time).total_seconds() / 60
            if duration == 0: duration = 1 
            events.append({
                "Event ID": group_id,
                "Start Time": start_time,
                "End Time": end_time,
                "Max PM10": group_data[pm_col].max(),
                "Duration (Mins)": round(duration, 2)
            })
        events_df = pd.DataFrame(events)

        st.markdown("---") # เส้นขีดคั่น
        st.header("🗑️ จัดการข้อมูล (Editor)")
        
        if not events_df.empty:
            st.write("เลือกช่วงเวลาที่จะ **ลบทิ้งทันที**:")
            
            # สร้าง List ตัวเลือก
            options = events_df['Event ID'].tolist()
            labels = [f"Event {row['Event ID']} ({row['Start Time'].strftime('%H:%M')})" for index, row in events_df.iterrows()]
            label_to_id = dict(zip(labels, options))
            
            selected_labels = st.multiselect("เลือกรายการ:", labels)
            
            # ปุ่มลบข้อมูล (อยู่ใน Sidebar)
            if st.button("🚨 ลบข้อมูลที่เลือก", use_container_width=True):
                if selected_labels:
                    events_to_delete = [label_to_id[label] for label in selected_labels]
                    st.session_state.data = df[~df['event_group'].isin(events_to_delete)].drop(columns=['is_exceed', 'event_group'])
                    st.success("ลบเสร็จสิ้น!")
                    st.rerun() # รีเฟรชทันที
        else:
            st.info("✅ ข้อมูลสะอาด (ไม่มีค่าเกิน)")

        st.markdown("---")
        # ปุ่มดาวน์โหลด (อยู่ใน Sidebar ล่างสุด)
        st.header("📥 ส่งออกไฟล์")
        csv_output = df.drop(columns=['is_exceed', 'event_group'], errors='ignore').to_csv(index=False).encode('utf-8')
        st.download_button(
            label="ดาวน์โหลดไฟล์ CSV ล่าสุด",
            data=csv_output,
            file_name="cleaned_pm10_data.csv",
            mime="text/csv",
            use_container_width=True
        )

    # ==========================================
    # 🟢 ส่วน MAIN PAGE (แสดงผลกราฟและตาราง)
    # ==========================================
    
    # 1. กราฟแสดงผล (เต็มจอ)
    st.subheader(f"📊 กราฟแสดงแนวโน้มค่าฝุ่น PM 10")
    
    fig = px.line(df, x=time_col, y=pm_col)
    fig.update_traces(line_color='#1f77b4')
    fig.add_hline(y=threshold, line_dash="dash", line_color="red", annotation_text=f"Limit ({threshold})")
    
    # ไฮไลท์จุดแดง
    exceed_data = df[df[pm_col] > threshold]
    if not exceed_data.empty:
        fig.add_trace(go.Scatter(
            x=exceed_data[time_col], y=exceed_data[pm_col],
            mode='markers', name='Exceeded', marker=dict(color='red', size=6)
        ))
    
    # ปรับ Layout กราฟให้เต็มพื้นที่และสวยงาม
    fig.update_layout(
        margin=dict(l=20, r=20, t=30, b=20),
        height=450,
        hovermode="x unified"
    )
    st.plotly_chart(fig, use_container_width=True)

    # 2. ตารางช่วงเวลา (เต็มจอ)
    st.subheader("⚠️ รายละเอียดช่วงเวลาที่ค่าฝุ่นเกินมาตรฐาน")
    
    if not events_df.empty:
        # จัดรูปแบบตารางให้ดูง่าย
        display_df = events_df.copy()
        display_df['Start Time'] = display_df['Start Time'].dt.strftime('%Y-%m-%d %H:%M:%S')
        display_df['End Time'] = display_df['End Time'].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        # ใช้ st.dataframe แบบเต็มความกว้าง
        st.dataframe(
            display_df, 
            use_container_width=True, 
            column_config={
                "Event ID": st.column_config.NumberColumn("Event ID", format="%d"),
                "Max PM10": st.column_config.NumberColumn("Max Value", format="%.2f"),
                "Duration (Mins)": st.column_config.NumberColumn("Duration (mins)", format="%.2f"),
            }
        )
    else:
        st.success("🎉 เยี่ยมมาก! ไม่พบช่วงเวลาที่ค่าฝุ่นเกินมาตรฐาน")

elif st.session_state.data is None:
    st.info("👆 กรุณาอัปโหลดไฟล์ CSV เพื่อเริ่มใช้งาน")
