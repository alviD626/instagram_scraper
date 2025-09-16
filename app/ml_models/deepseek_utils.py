import requests
from app.core.config import *
import json
import base64
from io import BytesIO
from app.utils.logger_setup import logger

tagging_configs = TaggingConfigs()


def download_image_as_base64(image_url):
    """Download image from URL and convert to base64 for OpenAI API"""
    try:
        # Add headers to mimic a browser request
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        logger.info(f"Downloading image from: {image_url}")
        response = requests.get(image_url, headers=headers, timeout=30)
        
        if response.status_code != 200:
            logger.error(f"Failed to download image. Status: {response.status_code}")
            return None
            
        # Get content type
        content_type = response.headers.get('content-type', 'image/jpeg')
        if not content_type.startswith('image/'):
            logger.error(f"Invalid content type: {content_type}")
            return None
            
        # Check image size (OpenAI has a 20MB limit)
        image_size_mb = len(response.content) / (1024 * 1024)
        if image_size_mb > 20:
            logger.error(f"Image too large: {image_size_mb:.2f}MB (OpenAI limit is 20MB)")
            return None
        
        # Convert to base64
        image_data = base64.b64encode(response.content).decode('utf-8')
        data_url = f"data:{content_type};base64,{image_data}"
        
        logger.info(f"Successfully converted image to base64 ({image_size_mb:.2f}MB, {len(image_data)} characters)")
        return data_url
        
    except requests.exceptions.Timeout:
        logger.error("Timeout downloading image")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Error downloading image: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error downloading image: {e}")
        return None


# real code
def get_deepseek_response(model_name, prompt, image_url):

    cookies = {
        "abuse_interstitial": tagging_configs.deepseek_api,
    }

    headers = {
        "accept": "application/json",
        "accept-language": "en-US,en;q=0.9",
        "content-type": "application/json",
        # 'cookie': 'abuse_interstitial=01d2-123-200-6-154.ngrok-free.app',
        "origin": tagging_configs.deepseek_api,
        "priority": "u=1, i",
        "referer": tagging_configs.deepseek_api,
        "sec-ch-ua": '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    }

    json_data = {
        "model": model_name,
        "messages": [
            {
                "content": [
                    {
                        "type": "text",
                        "text": prompt,
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_url,
                        },
                    },
                ],
                "role": "user",
            },
        ],
        "temperature": 0.0,
        "top_p": 1,
        "logprobs": False,
        "top_logprobs": 0,
        "n": 1,
        "max_tokens": None,
        "stop": None,
        "stream": False,
        "presence_penalty": 0,
        "frequency_penalty": 0,
        "user": "string",
        "repetition_penalty": 1,
        "session_id": -1,
        "ignore_eos": False,
        "skip_special_tokens": True,
        "top_k": 40,
    }
    response = requests.post(
        f"{tagging_configs.deepseek_api}/v1/chat/completions",
        cookies=cookies,
        headers=headers,
        json=json_data,
        verify=False,
    )

    try:
        response = json.loads(response.content.decode("utf-8"))
    except Exception as e:
        logger.critical(f"ResponseStatus Code.{response.status_code}.\n error: {e}")

    try:
        content = response["choices"][0]["message"]["content"]

    except Exception as e:
        logger.warning(f"Failed to get response from Deepseek: {e}")
        content = ""

    return content





# def get_openai_response(prompt, image_url):
#     """Get response from OpenAI GPT-4 Vision API"""
    
#     # Check if API key is configured
#     if not tagging_configs.openai_api_key:
#         logger.error("OpenAI API key not configured. Please set OPENAI_API_KEY environment variable.")
#         return ""
    
#     # Download and convert image to base64
#     logger.info("Converting image to base64 for OpenAI API...")
#     base64_image = download_image_as_base64(image_url)
#     if not base64_image:
#         logger.error("Failed to download and convert image to base64")
#         return ""
    
#     # Model priority list (fallback options)
#     model_priority = [
#         tagging_configs.openai_model,  # User configured model
#         "gpt-4o",                      # Primary current model
#         "gpt-4o-mini",                 # Fallback option
#         "gpt-4-turbo"                  # Additional fallback
#     ]
    
#     headers = {
#         "Authorization": f"Bearer {tagging_configs.openai_api_key}",
#         "Content-Type": "application/json"
#     }

#     # Try models in priority order
#     for model in model_priority:
#         logger.info(f"Attempting to use OpenAI model: {model}")
        
#         json_data = {
#             "model": model,
#             "messages": [
#                 {
#                     "role": "user",
#                     "content": [
#                         {
#                             "type": "text",
#                             "text": prompt,
#                         },
#                         {
#                             "type": "image_url",
#                             "image_url": {
#                                 "url": base64_image,  # Use base64 data URL instead of direct URL
#                                 "detail": "high"
#                             }
#                         },
#                     ],
#                 },
#             ],
#             "temperature": 0.2,
#             "max_tokens": 1000  # Increased for better responses
#         }
        
#         try:
#             response = requests.post(
#                 f"{tagging_configs.openai_api_url}/v1/chat/completions",
#                 headers=headers,
#                 json=json_data,
#                 timeout=60  # 60 second timeout
#             )
            
#             if response.status_code == 200:
#                 response_data = response.json()
#                 content = response_data["choices"][0]["message"]["content"]
                
#                 # Check for truncated response
#                 if content and len(content.strip()) < 10:
#                     logger.warning(f"Got potentially truncated response: '{content[:50]}...'")
                    
#                 logger.info(f"Successfully got OpenAI response using {model} ({len(content)} characters)")
#                 return content
            
#             elif response.status_code == 404 and "model" in response.text.lower():
#                 logger.warning(f"Model {model} not found or deprecated, trying next model...")
#                 continue  # Try next model
            
#             elif response.status_code == 400 and "invalid_image_url" in response.text:
#                 logger.error(f"Invalid image URL error with {model}. This usually means the image couldn't be accessed.")
#                 # Don't continue to next model for image issues, they'll all fail the same way
#                 return ""
                
#             else:
#                 logger.error(f"OpenAI API error with {model}. Status: {response.status_code}, Response: {response.text}")
#                 continue  # Try next model
                
#         except requests.exceptions.Timeout:
#             logger.error(f"OpenAI API request timed out with {model}, trying next model...")
#             continue
#         except requests.exceptions.RequestException as e:
#             logger.error(f"OpenAI API request failed with {model}: {e}, trying next model...")
#             continue
#         except json.JSONDecodeError as e:
#             logger.error(f"Failed to parse OpenAI response JSON with {model}: {e}, trying next model...")
#             continue
#         except (KeyError, IndexError) as e:
#             logger.error(f"Failed to extract content from OpenAI response with {model}: {e}, trying next model...")
#             continue
    
#     # If all models failed
#     logger.error("All OpenAI models failed. Please check your API key and model availability.")
#     return ""


# def get_deepseek_response(prompt, image_url):
#     """
#     Wrapper function for backward compatibility.
#     Now uses OpenAI API instead of DeepSeek.
#     """
#     logger.info("Using OpenAI API for image analysis")
#     return get_openai_response(prompt, image_url)