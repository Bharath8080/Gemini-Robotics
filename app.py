import streamlit as st
import time
from PIL import Image
import base64
from io import BytesIO
import json
import re
from google import genai
from google.genai import types

# Helper Functions (from your original code)
def parse_json(json_output):
    """Parse JSON from markdown fencing"""
    lines = json_output.splitlines()
    for i, line in enumerate(lines):
        if line == "```json":
            json_output = "\n".join(lines[i+1:])
            json_output = json_output.split("```")[0]
            break
    return json_output

def generate_bounding_box_html(pil_image, boxes_json):
    """Generate HTML visualization for bounding boxes"""
    buffered = BytesIO()
    pil_image.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    boxes_json = parse_json(boxes_json)

    return f"""
<!DOCTYPE html>
<html>
<head>
    <title>Bounding Box Visualization</title>
    <style>
        body {{
            margin: 0;
            padding: 0;
            background: #0e1117;
            color: #fafafa;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            overflow: hidden;
        }}

        #container {{
            position: relative;
            width: 100%;
        }}

        #canvas {{
            max-width: 100%;
            max-height: 100%;
            border-radius: 8px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
        }}

        .box-overlay {{
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            pointer-events: none;
        }}

        .bounding-box {{
            position: absolute;
            border: 2px solid #2962FF;
            background-color: rgba(41, 98, 255, 0.1);
            border-radius: 4px;
            opacity: 0;
            transition: all 0.3s ease-in;
            pointer-events: auto;
            cursor: pointer;
        }}

        .bounding-box.visible {{
            opacity: 1;
        }}

        .bounding-box.fade-out {{
            opacity: 0.3;
            border-color: rgba(41, 98, 255, 0.4);
            background-color: rgba(41, 98, 255, 0.05);
        }}

        .bounding-box.highlight {{
            border-color: #FF4081;
            border-width: 3px;
            background-color: rgba(255, 64, 129, 0.15);
            box-shadow: 0 0 20px rgba(255, 64, 129, 0.4);
            z-index: 100;
        }}

        .box-label {{
            position: absolute;
            background-color: #2962FF;
            color: #fff;
            font-size: 11px;
            padding: 3px 6px;
            border-radius: 3px;
            transform: translateY(-100%);
            white-space: nowrap;
            opacity: 0;
            transition: all 0.3s ease-in;
            box-shadow: 0 2px 8px rgba(41, 98, 255, 0.4);
            font-weight: 500;
            top: -2px;
            left: -2px;
        }}

        .box-label.visible {{
            opacity: 1;
        }}

        .box-label.fade-out {{
            opacity: 0.5;
            background-color: rgba(41, 98, 255, 0.7);
        }}

        .box-label.highlight {{
            background-color: #FF4081;
            box-shadow: 0 2px 8px rgba(255, 64, 129, 0.4);
            transform: translateY(-100%) scale(1.05);
            z-index: 101;
        }}

        .stats-overlay {{
            position: absolute;
            top: 10px;
            right: 10px;
            background-color: rgba(14, 17, 23, 0.9);
            color: #fafafa;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 12px;
            border: 1px solid rgba(41, 98, 255, 0.3);
        }}
    </style>
</head>
<body>
    <div id="container">
        <canvas id="canvas"></canvas>
        <div id="boxOverlay" class="box-overlay"></div>
        <div id="statsOverlay" class="stats-overlay">
            Objects: <span id="objectCount">0</span>
        </div>
    </div>

    <script>
        function annotateBoundingBoxes(canvasWidth, canvasHeight) {{
            const boxesData = {boxes_json};
            const boxOverlay = document.getElementById('boxOverlay');
            const objectCount = document.getElementById('objectCount');
            boxOverlay.innerHTML = '';
            
            // Set overlay dimensions to match canvas
            boxOverlay.style.width = canvasWidth + 'px';
            boxOverlay.style.height = canvasHeight + 'px';

            const boxes = [];
            const labels = [];
            let validBoxCount = 0;

            boxesData.forEach((boxData, index) => {{
                if (!(boxData.hasOwnProperty("box_2d")) || !(boxData.hasOwnProperty("label")))
                    return;

                validBoxCount++;
                const [ymin, xmin, ymax, xmax] = boxData.box_2d;
                
                // Convert normalized coordinates to canvas coordinates
                const left = (xmin / 1000.0) * canvasWidth;
                const top = (ymin / 1000.0) * canvasHeight;
                const width = ((xmax - xmin) / 1000.0) * canvasWidth;
                const height = ((ymax - ymin) / 1000.0) * canvasHeight;

                const box = document.createElement('div');
                box.className = 'bounding-box';
                box.style.left = left + 'px';
                box.style.top = top + 'px';
                box.style.width = width + 'px';
                box.style.height = height + 'px';

                const boxLabel = document.createElement('div');
                boxLabel.className = 'box-label';
                boxLabel.textContent = boxData.label;
                box.appendChild(boxLabel);

                boxOverlay.appendChild(box);
                boxes.push(box);
                labels.push(boxLabel);

                setTimeout(() => {{
                    box.classList.add('visible');
                    boxLabel.classList.add('visible');
                }}, 100 + index * 50);

                const handleMouseEnter = () => {{
                    box.classList.add('highlight');
                    boxLabel.classList.add('highlight');
                    boxes.forEach((b, idx) => {{
                        if (b !== box) {{
                            b.classList.add('fade-out');
                            labels[idx].classList.add('fade-out');
                        }}
                    }});
                }};

                const handleMouseLeave = () => {{
                    box.classList.remove('highlight');
                    boxLabel.classList.remove('highlight');
                    boxes.forEach((b, idx) => {{
                        b.classList.remove('fade-out');
                        labels[idx].classList.remove('fade-out');
                    }});
                }};

                box.addEventListener('mouseenter', handleMouseEnter);
                box.addEventListener('mouseleave', handleMouseLeave);
            }});

            objectCount.textContent = validBoxCount;
        }}

        const canvas = document.getElementById('canvas');
        const ctx = canvas.getContext('2d');

        const img = new Image();
        img.onload = () => {{
            const container = document.getElementById('container');
            const containerWidth = container.offsetWidth;
            const aspectRatio = img.height / img.width;

            const canvasWidth = containerWidth;
            const canvasHeight = containerWidth * aspectRatio;

            canvas.width = canvasWidth;
            canvas.height = canvasHeight;
            
            ctx.drawImage(img, 0, 0, canvasWidth, canvasHeight);
            annotateBoundingBoxes(canvasWidth, canvasHeight);
        }};
        img.src = 'data:image/png;base64,{img_str}';
    </script>
</body>
</html>
"""

def generate_point_html(pil_image, points_json):
    """Generate HTML visualization for points"""
    buffered = BytesIO()
    pil_image.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    points_json = parse_json(points_json)

    return f"""
<!DOCTYPE html>
<html>
<head>
    <title>Point Visualization</title>
    <style>
        body {{
            margin: 0;
            padding: 0;
            background: #0e1117;
            color: #fafafa;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            overflow: hidden;
        }}

        #container {{
            position: relative;
            width: 100%;
            /* The height will be determined by the canvas */
        }}

        #canvas {{
            max-width: 100%;
            max-height: 100%;
            border-radius: 8px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
        }}

        .point-overlay {{
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            pointer-events: none;
        }}

        .point {{
            position: absolute;
            width: 12px;
            height: 12px;
            background-color: #2962FF;
            border: 2px solid #fff;
            border-radius: 50%;
            transform: translate(-50%, -50%);
            box-shadow: 0 0 40px rgba(41, 98, 255, 0.6);
            opacity: 0;
            transition: all 0.3s ease-in;
            pointer-events: auto;
        }}

        .point.visible {{
            opacity: 1;
        }}

        .point.fade-out {{
            animation: pointFadeOut 0.3s forwards;
        }}

        .point.highlight {{
            transform: translate(-50%, -50%) scale(1.1);
            background-color: #FF4081;
            box-shadow: 0 0 40px rgba(255, 64, 129, 0.6);
            z-index: 100;
        }}

        @keyframes pointFadeOut {{
            from {{
                opacity: 1;
            }}
            to {{
                opacity: 0.7;
            }}
        }}

        .point-label {{
            position: absolute;
            background-color: #2962FF;
            color: #fff;
            font-size: 12px;
            padding: 4px 8px;
            border-radius: 4px;
            transform: translate(15px, -10px);
            white-space: nowrap;
            opacity: 0;
            transition: all 0.3s ease-in;
            box-shadow: 0 2px 10px rgba(41, 98, 255, 0.4);
            pointer-events: auto;
            cursor: pointer;
            font-weight: 500;
        }}

        .point-label.visible {{
            opacity: 1;
        }}

        .point-label.fade-out {{
            opacity: 0.45;
        }}

        .point-label.highlight {{
            background-color: #FF4081;
            box-shadow: 0 2px 10px rgba(255, 64, 129, 0.4);
            transform: translate(15px, -10px) scale(1.05);
            z-index: 100;
        }}
    </style>
</head>
<body>
    <div id="container">
        <canvas id="canvas"></canvas>
        <div id="pointOverlay" class="point-overlay"></div>
    </div>

    <script>
        function annotatePoints(canvasWidth, canvasHeight) {{
            const pointsData = {points_json};
            const pointOverlay = document.getElementById('pointOverlay');
            pointOverlay.innerHTML = '';
            
            // Set overlay dimensions to match canvas
            pointOverlay.style.width = canvasWidth + 'px';
            pointOverlay.style.height = canvasHeight + 'px';

            const points = [];
            const labels = [];

            pointsData.forEach(pointData => {{
                if (!(pointData.hasOwnProperty("point")))
                  return;

                const point = document.createElement('div');
                point.className = 'point';
                const [y, x] = pointData.point;
                point.style.left = `${{(x/1000.0) * canvasWidth}}px`;
                point.style.top = `${{(y/1000.0) * canvasHeight}}px`;

                const pointLabel = document.createElement('div');
                pointLabel.className = 'point-label';
                pointLabel.textContent = pointData.label;
                point.appendChild(pointLabel);

                pointOverlay.appendChild(point);
                points.push(point);
                labels.push(pointLabel);

                setTimeout(() => {{
                    point.classList.add('visible');
                    pointLabel.classList.add('visible');
                }}, 100);

                const handleMouseEnter = () => {{
                    point.classList.add('highlight');
                    pointLabel.classList.add('highlight');
                    points.forEach((p, idx) => {{
                        if (p !== point) {{
                            p.classList.add('fade-out');
                            labels[idx].classList.add('fade-out');
                        }}
                    }});
                }};

                const handleMouseLeave = () => {{
                    point.classList.remove('highlight');
                    pointLabel.classList.remove('highlight');
                    points.forEach((p, idx) => {{
                        p.classList.remove('fade-out');
                        labels[idx].classList.remove('fade-out');
                    }});
                }};

                point.addEventListener('mouseenter', handleMouseEnter);
                point.addEventListener('mouseleave', handleMouseLeave);
                pointLabel.addEventListener('mouseenter', handleMouseEnter);
                pointLabel.addEventListener('mouseleave', handleMouseLeave);
            }});
        }}

        const canvas = document.getElementById('canvas');
        const ctx = canvas.getContext('2d');

        const img = new Image();
        img.onload = () => {{
            const container = document.getElementById('container');
            const containerWidth = container.offsetWidth;
            const aspectRatio = img.height / img.width;

            const canvasWidth = containerWidth;
            const canvasHeight = containerWidth * aspectRatio;

            canvas.width = canvasWidth;
            canvas.height = canvasHeight;
            
            ctx.drawImage(img, 0, 0, canvasWidth, canvasHeight);
            annotatePoints(canvasWidth, canvasHeight);
        }};
        img.src = 'data:image/png;base64,{img_str}';
    </script>
</body>
</html>
"""

def perform_analysis(client, image, analysis_mode, temperature, max_points=10, search_objects=None, max_boxes=25):
    """Perform image analysis based on the selected mode"""
    MODEL_ID = "gemini-robotics-er-1.5-preview"
    
    # Resize image for faster processing
    resized_img = image.resize(
        (800, int(800 * image.size[1] / image.size[0])), 
        Image.Resampling.LANCZOS
    )
    
    start_time = time.time()
    
    # Generate prompt based on analysis mode
    if analysis_mode == "General Detection":
        prompt = f"""
        Point to no more than {max_points} items in the image. The label returned should be an identifying name for the object detected.
        The answer should follow the json format: [{{"point": <point>, "label": <label1>}}, ...]. The points are in [y, x] format normalized to 0-1000.
        """
    elif analysis_mode == "Defined Objects":
        if not search_objects:
            raise ValueError("No search objects provided for defined object analysis")
        
        queries = [obj.strip() for obj in search_objects if obj.strip()]
        prompt = f"""
        Get all points matching the following objects: {', '.join(queries)}. The label returned should be an identifying name for the object detected.
        The answer should follow the json format: [{{"point": <point>, "label": <label1>}}, ...]. The points are in [y, x] format normalized to 0-1000.
        """
    else:  # 2D Bounding Boxes
        prompt = f"""
        Return bounding boxes as a JSON array with labels. Never return masks or code fencing. Limit to {max_boxes} objects. Include as many objects as you can identify in the image.
        If an object is present multiple times, name them according to their unique characteristic (colors, size, position, unique characteristics, etc..).
        The format should be as follows: [{{"box_2d": [ymin, xmin, ymax, xmax], "label": <label for the object>}}] normalized to 0-1000. The values in box_2d must only be integers
        """
    
    # Generate content
    image_response = client.models.generate_content(
        model=MODEL_ID,
        contents=[
            resized_img,
            prompt
        ],
        config=types.GenerateContentConfig(
            temperature=temperature,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )
    )
    
    end_time = time.time()
    processing_time = end_time - start_time
    
    return image_response.text, resized_img, processing_time

# Streamlit App
def main():
    st.set_page_config(page_title="Gemini Robotics-ER 1.5", page_icon="🦾", layout="wide")
    st.markdown(
        "<div style='text-align: center;'><h1><span style='color: #0313fc;'>Gemini Robotics-ER 1.5🦾</span></h1></div>",
        unsafe_allow_html=True,
    )

    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # API Key input
        api_key = st.text_input(
            "Google API Key", 
            type="password",
            help="Enter your Google API key to use the Gemini model"
        )
        
        # Analysis Mode Selection
        st.subheader("🔍 Analysis Mode")
        analysis_mode = st.radio(
            "Choose analysis type:",
            ["General Detection", "Defined Objects", "2D Bounding Boxes"],
            help="General Detection: Find various objects automatically\nDefined Objects: Search for specific objects you specify\n2D Bounding Boxes: Draw bounding boxes around detected objects"
        )
        
        # Model parameters
        st.subheader("Model Parameters")
        temperature = st.slider("Temperature", 0.0, 1.0, 0.8, 0.1)
        
        if analysis_mode == "General Detection":
            max_points = st.slider("Max Points to Detect", 1, 20, 10, 1)
            max_boxes = None
        elif analysis_mode == "2D Bounding Boxes":
            max_boxes = st.slider("Max Bounding Boxes", 1, 50, 15, 1)
            max_points = None
        else:
            max_points = None
            max_boxes = None
            st.subheader("🎯 Search Objects")
            st.write("Enter objects to search for (one per line):")
            
            # Object input using text_area
            search_text = st.text_area(
                "Objects to find:",
                value="bread\nstarfruit\nbanana",
                height=100,
                help="Enter each object name on a new line"
            )
            
            # Parse search objects
            search_objects = [obj.strip() for obj in search_text.split('\n') if obj.strip()]
            
            if search_objects:
                st.write(f"**Searching for:** {', '.join(search_objects)}")
            else:
                st.warning("Please enter at least one object to search for.")

        st.header("📤 Upload Image")
        uploaded_file = st.file_uploader(
            "Choose an image...", 
            type=["jpg", "jpeg", "png"],
            help="Upload an image file to analyze"
        )
        
        # Analyze button
        analyze_enabled = api_key and uploaded_file is not None
        if analysis_mode == "Defined Objects":
            analyze_enabled = analyze_enabled and bool(search_objects)
            
        if st.button("🔍 Analyze Image", type="primary", disabled=not analyze_enabled, width="stretch"):
            st.session_state.analyze_clicked = True

    # Check if we have analysis results to show side by side
    show_results = hasattr(st.session_state, 'analysis_result') and st.session_state.analysis_result

    if show_results:
        # Side by side layout for image and results
        col1, col2 = st.columns([1, 1], gap="medium")
        
        with col1:
            st.header("📤 Original Image")
            if hasattr(st.session_state, 'original_image'):
                st.image(st.session_state.original_image, caption="Original Image", width="stretch")
                st.info(f"**Image Size:** {st.session_state.original_image.size[0]} x {st.session_state.original_image.size[1]} pixels")
        
        with col2:
            st.header("🎯 Interactive Detection")
            
            # Generate and display the interactive visualization
            try:
                processed_image = st.session_state.processed_image
                
                # Choose visualization based on analysis mode
                if st.session_state.get('analysis_mode') == "2D Bounding Boxes":
                    html_content = generate_bounding_box_html(
                        processed_image, 
                        st.session_state.analysis_result
                    )
                else:
                    html_content = generate_point_html(
                        processed_image, 
                        st.session_state.analysis_result
                    )
                    
                st.components.v1.html(html_content, height=600, scrolling=False)
                
            except Exception as e:
                st.error(f"Error generating visualization: {str(e)}")
        
        # Results section below
        st.header("📊 Detection Results")
        
        col1, col2, col3 = st.columns([1, 1, 2])
        with col1:
            st.metric("Processing Time", f"{st.session_state.processing_time:.2f}s")
        with col2:
            # Parse and count detected objects
            try:
                parsed_data = json.loads(parse_json(st.session_state.analysis_result))
                if st.session_state.get('analysis_mode') == "2D Bounding Boxes":
                    object_count = len([b for b in parsed_data if "box_2d" in b and "label" in b])
                else:
                    object_count = len([p for p in parsed_data if "label" in p and "point" in p])
                st.metric("Objects Detected", object_count)
            except:
                st.metric("Objects Detected", "Error")
        with col3:
            pass
        
        # Display detected objects list
        try:
            parsed_data = json.loads(parse_json(st.session_state.analysis_result))
            analysis_mode_display = st.session_state.get('analysis_mode', 'General Detection')
            
            if parsed_data:
                st.subheader("📋 Detected Objects")
                
                # Create a more organized display
                cols = st.columns(3)
                
                if analysis_mode_display == "2D Bounding Boxes":
                    for i, box_data in enumerate(parsed_data):
                        if "label" in box_data and "box_2d" in box_data:
                            ymin, xmin, ymax, xmax = box_data["box_2d"]
                            width = xmax - xmin
                            height = ymax - ymin
                            center_x = (xmin + xmax) / 2
                            center_y = (ymin + ymax) / 2
                            
                            col_idx = i % 3
                            with cols[col_idx]:
                                st.write(f"**{i+1}.** {box_data['label']}")
                                st.caption(f"Center: ({center_x/10:.1f}%, {center_y/10:.1f}%)")
                                st.caption(f"Size: {width/10:.1f}% × {height/10:.1f}%")
                else:
                    for i, point_data in enumerate(parsed_data):
                        if "label" in point_data and "point" in point_data:
                            y, x = point_data["point"]
                            col_idx = i % 3
                            with cols[col_idx]:
                                st.write(f"**{i+1}.** {point_data['label']}")
                                st.caption(f"Position: ({x/10:.1f}%, {y/10:.1f}%)")
            else:
                if st.session_state.get('analysis_mode') == "Defined Objects":
                    st.warning(f"None of the searched objects ({', '.join(st.session_state.get('searched_objects', []))}) were found in the image.")
                else:
                    st.warning("No objects detected in the image.")
        except Exception as e:
            st.error(f"Error parsing detection results: {str(e)}")
            
        # Add button to analyze new image
        st.divider()
        if st.button("🔄 Analyze New Image", type="secondary"):
            # Clear session state
            keys_to_clear = ['analysis_result', 'processed_image', 'processing_time', 'original_image', 
                           'analysis_mode', 'searched_objects', 'analyze_clicked']
            for key in keys_to_clear:
                if key in st.session_state:
                    del st.session_state[key]
            st.rerun()
    
    else:
        # Initial upload interface
        if uploaded_file is not None:
            image = Image.open(uploaded_file)
            # Center the image
            col1, col2, col3 = st.columns([1, 2, 1])
            with col2:
                st.image(image, caption="Uploaded Image", width="stretch")
                # st.info(f"**Image Size:** {image.size[0]} x {image.size[1]} pixels")
            
            # Store original image in session state for analysis
            st.session_state.original_image = image

            if st.session_state.get('analyze_clicked'):
                st.session_state.analyze_clicked = False  # Reset click state
                
                if api_key:
                    try:
                        with st.spinner("Analyzing image... This may take a moment."):
                            # Initialize the client
                            client = genai.Client(api_key=api_key)
                            
                            # Prepare analysis parameters
                            analysis_params = {
                                'client': client,
                                'image': image,
                                'analysis_mode': analysis_mode,
                                'temperature': temperature
                            }
                            
                            if analysis_mode == "General Detection":
                                analysis_params['max_points'] = max_points
                            elif analysis_mode == "2D Bounding Boxes":
                                analysis_params['max_boxes'] = max_boxes
                            else:  # Defined Objects
                                analysis_params['search_objects'] = search_objects
                                
                            # Perform analysis
                            analysis_result, processed_image, processing_time = perform_analysis(**analysis_params)
                            
                            # Store results in session state
                            st.session_state.analysis_result = analysis_result
                            st.session_state.processed_image = processed_image
                            st.session_state.processing_time = processing_time
                            st.session_state.analysis_mode = analysis_mode
                            
                            if analysis_mode == "Defined Objects":
                                st.session_state.searched_objects = search_objects
                            
                            st.success(f"Analysis completed in {processing_time:.2f} seconds!")
                            time.sleep(1)  # Brief pause to show success message
                            st.rerun()  # Refresh to show results
                            
                    except Exception as e:
                        st.error(f"Error during analysis: {str(e)}")
                        st.info("Please check your API key and settings, then try again.")
        #else:
            #st.info("Please upload an image using the sidebar to begin analysis.")

if __name__ == "__main__":
    main()
